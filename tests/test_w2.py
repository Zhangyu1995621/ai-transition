"""W2 验收测试：任务点1 配置校验 + 任务点2 异步客户端 + 任务点3 日志/ContextVar。

配置与日志用例不依赖真实 .env；客户端用例用 httpx.MockTransport 假响应，
全部不联网，保证在干净的 CI 环境也能全绿。
"""
import asyncio
import io
import json
import os

import httpx  # type: ignore
import pytest
from pydantic import SecretStr, ValidationError
from tenacity import wait_none  # type: ignore

from src.clients.base import RETRY_POLICY, AsyncLLMClient  # type: ignore
from src.config import Settings, get_settings, settings_snapshot
from src.logging_conf import bind_request_id, get_logger, request_id
from src.schemas import ChatRequest, ChatResponse

FAST = dict(RETRY_POLICY, wait=wait_none())  # 单测里取消退避等待，跑得快
OK = {"choices": [{"message": {"content": "pong"}}], "usage": {"total_tokens": 7}}


@pytest.fixture(autouse=True)
def clean_app_env(monkeypatch):
    """清掉本机可能残留的 APP_ 环境变量，让每个用例从确定状态开始。"""
    for k in list(os.environ):
        if k.startswith("APP_"):
            monkeypatch.delenv(k, raising=False)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _settings(**kw):
    kw.setdefault("openai_api_key", SecretStr("sk-test-ABCD"))
    return Settings(_env_file=None, **kw)


def test_missing_required_key_names_field():
    """删掉必填键 -> 启动即抛 ValidationError，错误信息点名字段。"""
    with pytest.raises(ValidationError) as e:
        Settings(_env_file=None)
    assert "openai_api_key" in str(e.value)


def test_secret_str_never_leaks():
    """SecretStr 在 str / repr / 脱敏快照里都不出现明文。"""
    s = _settings()
    assert "sk-test" not in str(s.openai_api_key)
    assert "sk-test" not in repr(s)
    assert "sk-test" not in str(s)
    snap = settings_snapshot(s)
    assert snap["openai_api_key"] == "****ABCD"
    assert "sk-test" not in json.dumps(snap, ensure_ascii=False)


def test_valid_input_is_coerced_and_stripped():
    """合法输入被正确转换：字符串数字转 int、question 去首尾空格。"""
    r = ChatRequest(question="  hi  ", top_k="5")
    assert r.question == "hi" and r.top_k == 5
    assert ChatRequest(question="hi").top_k == 5
    resp = ChatResponse(request_id="r1", model="m", content="ok", latency_ms=1.0)
    assert resp.usage == {} and resp.latency_ms == 1.0


def test_invalid_inputs_raise_with_field_path():
    """缺字段 / 类型错 / 越界 / 全空白 -> ValidationError 且含字段路径。"""
    cases = [
        ({"question": ""}, "question"),
        ({"question": "   "}, "question"),
        ({"question": "x", "top_k": 0}, "top_k"),
        ({"question": "x", "top_k": 21}, "top_k"),
        ({"top_k": 5}, "question"),
    ]
    for kw, field in cases:
        with pytest.raises(ValidationError) as e:
            ChatRequest(**kw)
        assert field in str(e.value), kw


def test_config_priority_ctor_over_env_over_default(monkeypatch):
    """优先级：构造参数 > 环境变量 > 默认值。"""
    assert _settings().model_name == "deepseek-chat"
    monkeypatch.setenv("APP_MODEL_NAME", "from-env")
    assert _settings().model_name == "from-env"
    assert _settings(model_name="from-ctor").model_name == "from-ctor"


def test_cross_field_and_numeric_constraints():
    """model_validator 跨字段校验 + Field 数值边界。"""
    with pytest.raises(ValidationError) as e:
        _settings(env="prod", debug=True)
    assert "prod" in str(e.value) or "debug" in str(e.value)
    with pytest.raises(ValidationError) as e2:
        _settings(request_timeout=200)
    assert "request_timeout" in str(e2.value)
    with pytest.raises(ValidationError):
        _settings(env="staging")
    with pytest.raises(ValidationError):
        _settings(max_concurrency=51)


def test_get_settings_is_cached_singleton(monkeypatch):
    """@lru_cache 保证配置只解析一次。"""
    monkeypatch.setenv("APP_OPENAI_API_KEY", "sk-env-ONLY-9999")
    a = get_settings()
    b = get_settings()
    assert a is b
    assert isinstance(a.openai_api_key, SecretStr)


def test_settings_snapshot_is_json_safe_and_masked():
    """配置快照可 JSON 序列化，且密钥只留后 4 位。"""
    s = _settings(openai_api_key=SecretStr("sk-abcdefgh-1234"))
    snap = settings_snapshot(s)
    row = json.loads(json.dumps(snap, ensure_ascii=False))
    assert row["openai_api_key"] == "****1234"
    assert "sk-abcdefgh" not in json.dumps(snap, ensure_ascii=False)
    assert set(row) >= {"env", "model_name", "request_timeout", "max_concurrency"}


def test_json_log_injects_request_id():
    """Filter 自动注入链路 ID，extra 业务字段进入单行 JSON。"""
    lg = get_logger("w2.test")
    assert len(lg.handlers) == 1  # get_logger 幂等，不会重复挂 handler
    handler, buf = lg.handlers[0], io.StringIO()
    original = handler.stream
    handler.stream = buf
    try:
        with bind_request_id("req-42"):
            lg.info("hello", extra={"model": "m", "latency_ms": 1.5})
    finally:
        handler.stream = original
    row = json.loads(buf.getvalue().strip().splitlines()[-1])
    assert row["msg"] == "hello"
    assert row["request_id"] == "req-42"
    assert row["model"] == "m"
    assert row["latency_ms"] == 1.5


def test_contextvar_does_not_bleed_across_tasks():
    """3 个并发 Task 各自持有独立 request_id，退出后不串线。"""
    async def worker(rid):
        with bind_request_id(rid):
            await asyncio.sleep(0.01)
            return request_id.get()

    async def main():
        return await asyncio.gather(*(worker(f"id-{i}") for i in range(3)))

    assert asyncio.run(main()) == ["id-0", "id-1", "id-2"]


def test_client_reads_settings():
    """客户端确实读 Settings：base_url / model / 超时 / 并发上限 / 密钥都来自配置。"""
    s = _settings(model_name="model-from-config", llm_base_url="https://mock.example/v1",
                  request_timeout=7, max_concurrency=3)
    seen = {}

    def handler(req):
        seen["url"] = str(req.url)
        seen["payload"] = json.loads(req.content)
        seen["auth"] = req.headers.get("Authorization")
        return httpx.Response(200, json=OK)

    async def main():
        async with AsyncLLMClient(settings=s, transport=httpx.MockTransport(handler),
                                 retry_policy=FAST) as c:
            # 白盒断言：客户端真的按配置建了超时、连接池与信号量
            assert c._client.timeout.read == 7
            assert c._sem._value == 3
            return await c.post_chat(ChatRequest(question="hi"), rid="cfg-1")

    r = asyncio.run(main())
    assert seen["url"] == "https://mock.example/v1/chat/completions"
    assert seen["payload"]["model"] == "model-from-config"
    assert seen["payload"]["messages"] == [{"role": "user", "content": "hi"}]
    assert seen["auth"] == "Bearer sk-test-ABCD"
    assert r.model == "model-from-config" and r.request_id == "cfg-1"
    assert r.content == "pong" and r.usage == {"total_tokens": 7}


def test_client_retry_and_short_circuit():
    """401 短路 1 次；429 / 5xx / 超时各重试 3 次；20 条并发在途峰值 <= 5。"""
    def run_expect(handler, expect_exc):
        calls = []

        def counted(req, h=handler, c=calls):
            c.append(1)
            return h(req)

        async def main():
            async with AsyncLLMClient(settings=_settings(),
                                      transport=httpx.MockTransport(counted),
                                      retry_policy=FAST) as c:
                with pytest.raises(expect_exc):
                    await c.post_chat(ChatRequest(question="hi"), rid="retry")

        asyncio.run(main())
        return len(calls)

    # 401 被 _post_once 短路成 PermissionError，不在重试白名单里，只发 1 次
    assert run_expect(lambda r: httpx.Response(401, json={"error": "bad key"}),
                      PermissionError) == 1
    # 429 / 5xx / 超时都属于 _is_retryable；reraise=True 抛原始异常
    for handler, exc in [
        (lambda r: httpx.Response(429, json={"error": "rate limit"}), httpx.HTTPStatusError),
        (lambda r: httpx.Response(503, json={"error": "unavailable"}), httpx.HTTPStatusError),
        (lambda r: (_ for _ in ()).throw(httpx.ReadTimeout("slow", request=r)), httpx.ReadTimeout),
    ]:
        assert run_expect(handler, exc) == 3

    # 20 条 gather：客户端自带 Semaphore(max_concurrency=5) 限流
    state = {"in_flight": 0, "peak": 0}

    async def slow_ok(req):
        state["in_flight"] += 1
        state["peak"] = max(state["peak"], state["in_flight"])
        await asyncio.sleep(0.01)
        state["in_flight"] -= 1
        return httpx.Response(200, json=OK)

    async def batch():
        async with AsyncLLMClient(settings=_settings(),
                                  transport=httpx.MockTransport(slow_ok),
                                  retry_policy=FAST) as c:
            return await c.chat_batch([ChatRequest(question=f"q{i}") for i in range(20)])

    rs = asyncio.run(batch())
    assert len(rs) == 20 and all(r.content == "pong" for r in rs)
    assert 1 < state["peak"] <= 5
