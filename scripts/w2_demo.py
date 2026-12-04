"""W2 演示：不联网跑通配置 -> 校验 -> 异步调用 -> 结构化日志 -> 故障演练。"""
import asyncio
import os
import sys

import httpx  # pyright: ignore[reportMissingImports]
from tenacity import wait_none # type: ignore

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.clients.base import RETRY_POLICY, AsyncLLMClient # type: ignore
from src.config import Settings, settings_snapshot # type: ignore
from src.logging_conf import get_logger # type: ignore
from src.schemas import ChatRequest # type: ignore

log = get_logger("w2_demo")

S = Settings(_env_file=None, openai_api_key="sk-demo-ONLY-FOR-LOCAL-9999")
print("配置快照:", settings_snapshot(S))

OK = {"choices": [{"message": {"content": "pong"}}], "usage": {"total_tokens": 7}}


def make_client(handler, policy=None):
    return AsyncLLMClient(
        settings=S,
        transport=httpx.MockTransport(handler),
        retry_policy=policy or dict(RETRY_POLICY, wait=wait_none()),
    )


async def main():
    # 1) 正常调用
    async with make_client(lambda r: httpx.Response(200, json=OK)) as c:
        r = await c.post_chat(ChatRequest(question="  hello  "), rid="rid-1")
        print("正常返回:", r.content, "耗时(ms):", r.latency_ms)

    # 2) 20 条并发（在途 <= 5，gather 保持顺序）
    async with make_client(lambda r: httpx.Response(200, json=OK)) as c:
        rs = await c.chat_batch([ChatRequest(question=f"q{i}") for i in range(20)])
        print("并发条数:", len(rs))

    # 3) 故障演练：401 只请求 1 次；429 与超时各重试 3 次
    for label, handler in [
        ("401", lambda r: httpx.Response(401, json={"error": "bad key"})),
        ("429", lambda r: httpx.Response(429, json={"error": "rate limit"})),
        ("timeout", lambda r: (_ for _ in ()).throw(httpx.ReadTimeout("slow", request=r))),
    ]:
        calls = {"n": 0}

        def counted(req, h=handler, c=calls):
            c["n"] += 1
            return h(req)

        async with make_client(counted) as c:
            try:
                await c.post_chat(ChatRequest(question="hi"), rid="drill-" + label)
            except Exception as e:
                log.warning("drill.finished", extra={"case": label, "err_type": type(e).__name__,
                                                     "requests": calls["n"]})
        print(f"演练 {label}: 实际请求 {calls['n']} 次")


if __name__ == "__main__":
    asyncio.run(main())