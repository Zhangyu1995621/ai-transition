import asyncio
import time

import httpx # type: ignore
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential_jitter # type: ignore

from ..config import Settings, get_settings
from ..logging_conf import bind_request_id, get_logger, request_id # type: ignore
from ..schemas import ChatRequest, ChatResponse

log = get_logger(__name__)


def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, (httpx.TimeoutException, httpx.TransportError)):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        code = exc.response.status_code
        return code == 429 or 500 <= code < 600
    return False


RETRY_POLICY = dict(
    stop=stop_after_attempt(3),
    wait=wait_exponential_jitter(initial=1, max=8),
    retry=retry_if_exception(_is_retryable),
    reraise=True,
)


class AsyncLLMClient:
    def __init__(self, settings: Settings | None = None, *,
                 transport: httpx.AsyncBaseTransport | None = None,
                 retry_policy: dict | None = None,
                 max_concurrency: int | None = None):
        self.s = settings or get_settings()
        self._sem = asyncio.Semaphore(max_concurrency or self.s.max_concurrency)
        self._client = httpx.AsyncClient(
            base_url=self.s.llm_base_url,
            headers={"Authorization": f"Bearer {self.s.openai_api_key.get_secret_value()}"},
            timeout=httpx.Timeout(self.s.request_timeout, connect=5),
            limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
            transport=transport,
        )
        self._post = retry(**(retry_policy or RETRY_POLICY))(self._post_once)

    async def _post_once(self, payload: dict) -> dict:
        async with self._sem:
            r = await self._client.post("/chat/completions", json=payload)
            if r.status_code == 401:
                raise PermissionError("bad api key")
            r.raise_for_status()
            return r.json()

    async def post_chat(self, req: ChatRequest, rid: str | None = None) -> ChatResponse:
        with bind_request_id(rid) as cur_rid:
            payload = {"model": self.s.model_name,
                       "messages": [{"role": "user", "content": req.question}],
                       "stream": False}
            t0 = time.perf_counter()
            log.info("llm.call.start", extra={"model": self.s.model_name,
                                              "prompt_len": len(req.question)})
            try:
                data = await self._post(payload)
            except Exception as e:
                log.error("llm.call.fail",
                          extra={"err_type": type(e).__name__,
                                 "latency_ms": round((time.perf_counter() - t0) * 1000, 1)},
                          exc_info=True)
                raise
            latency_ms = round((time.perf_counter() - t0) * 1000, 1)
            content = data["choices"][0]["message"]["content"]
            log.info("llm.call.ok", extra={"model": self.s.model_name, "status": 200,
                                           "latency_ms": latency_ms,
                                           "tokens": data.get("usage", {}).get("total_tokens", 0)})
            return ChatResponse(request_id=cur_rid, model=self.s.model_name,
                                content=content, latency_ms=latency_ms,
                                usage=data.get("usage", {}))

    async def chat_batch(self, reqs: list[ChatRequest]) -> list[ChatResponse]:
        return await asyncio.gather(*(self.post_chat(r) for r in reqs))

    async def aclose(self) -> None:
        await self._client.aclose()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        await self.aclose()