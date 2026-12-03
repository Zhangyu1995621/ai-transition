"""W2 任务点1：pydantic 数据校验与配置管理的验收测试。

刻意不依赖真实 .env、logging_conf 或 clients，保证在干净的 CI 环境也能全绿。
"""
import json
import os

import pytest
from pydantic import SecretStr, ValidationError

from src.config import Settings, get_settings, settings_snapshot
from src.schemas import ChatRequest, ChatResponse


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
