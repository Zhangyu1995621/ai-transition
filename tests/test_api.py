"""W3 接口层测试：测的是「契约」而不是业务实现。

断言覆盖：路由匹配、参数校验、状态码、响应模型过滤、统一错误结构、链路 ID。
真实数据库与缓存一致性留给 W7 的集成测试，这一层故意不碰。
"""
import httpx                                          # MockTransport 用来伪造上游响应
from fastapi.testclient import TestClient              # 500 兜底用例需要单独构造客户端
from pydantic import SecretStr                        # 构造 Settings 时的密钥类型
from tenacity import wait_none                        # 取消退避等待，让测试跑得快

from src.api.deps import get_llm, get_repo            # 需要被 dependency_overrides 覆盖的依赖
from src.api.main import app                          # 待测应用
from src.clients.base import RETRY_POLICY, AsyncLLMClient  # W2 客户端，/chat 用例复用
from src.config import Settings                       # W2 配置对象

OK = {"choices": [{"message": {"content": "pong"}}], "usage": {"total_tokens": 7}}  # 假的上游响应


class FakeRepo:
    """显式假实现：证明 app.dependency_overrides 能整体换掉数据层。"""

    def __init__(self) -> None:                       # 构造时准备一条固定数据
        self.rows = {999: {"id": 999, "title": "fake", "filename": "f.pdf",
                           "created_at": "2026-01-01T00:00:00Z"}}

    def create(self, body):                           # 签名与 DocRepo 契约一致即可
        return self.rows[999]                         # 固定返回同一条

    def get(self, doc_id):                            # 只认 999
        return self.rows.get(doc_id)

    def list(self, limit):                            # 返回固定列表
        return list(self.rows.values())[:limit]

    def delete(self, doc_id):                         # 固定返回 True
        return True


class BoomRepo:
    """故意抛异常的假实现，用来验证 500 兜底 handler。"""

    def create(self, body):                           # 一调用就炸
        raise RuntimeError("kaboom")


def test_health_ok(client):
    """健康检查永远 200，且不依赖任何外部资源。"""
    r = client.get("/health")                         # 发起 GET
    assert r.status_code == 200                       # 状态码
    assert r.json() == {"status": "ok"}               # 响应体结构


def test_create_ok_filters_internal_field_and_sets_location(client):
    """201 + Location 头；出参模型把 internal_note 过滤掉。"""
    r = client.post("/documents", json={"title": "手册", "filename": "a.pdf"})  # 合法请求体
    assert r.status_code == 201                       # 创建成功用 201
    body = r.json()                                   # 解析响应 JSON
    assert body["id"] == 1 and body["title"] == "手册"  # 字段完整
    assert "internal_note" not in body                # 关键：内部字段没有泄露
    assert r.headers["Location"] == "/documents/1"    # REST 惯例的 Location 头


def test_create_missing_field_returns_unified_422(client):
    """缺 title -> 统一错误结构，且错误明细定位到具体字段。"""
    r = client.post("/documents", json={"filename": "a.pdf"})  # 故意漏掉必填字段
    assert r.status_code == 422                       # pydantic 在进视图前就拦下
    body = r.json()                                   # 统一错误体
    assert body["code"] == "INVALID_PARAM"            # 业务码，不是默认的 detail
    assert body["request_id"] != "-"                  # 中间件一定注入了链路 ID
    assert body["data"]["errors"][0]["loc"][-1] == "title"  # 精确到字段名


def test_create_wrong_type_returns_422(client):
    """tags 传字符串而不是数组 -> 422，证明类型校验生效。"""
    r = client.post("/documents", json={"title": "x", "filename": "a.pdf", "tags": "oops"})
    assert r.status_code == 422                       # 类型不匹配
    assert r.json()["code"] == "INVALID_PARAM"        # 仍是统一结构


def test_limit_out_of_range_returns_422(client):
    """Query(ge=1, le=100) 把边界写进声明，limit=0 直接 422。"""
    r = client.get("/documents?limit=0")              # 越界查询参数
    assert r.status_code == 422                       # 不会进到视图函数
    assert r.json()["code"] == "INVALID_PARAM"        # 统一错误码


def test_get_missing_returns_unified_404(client):
    """查不存在的 ID -> 404 且映射成 DOC_NOT_FOUND 业务码。"""
    r = client.get("/documents/12345")                # 仓储里没有这条
    assert r.status_code == 404                       # HTTP 语义正确
    assert r.json()["code"] == "DOC_NOT_FOUND"        # 业务码来自 _STATUS_CODE 映射表


def test_get_non_integer_id_returns_422(client):
    """路径参数声明为 int，传 abc 直接 422 而不是 500。"""
    r = client.get("/documents/abc")                  # 非整数路径参数
    assert r.status_code == 422                       # 路径参数同样走 pydantic 校验
    assert r.json()["code"] == "INVALID_PARAM"        # 统一结构


def test_list_and_delete_flow(client):
    """创建两条 -> 列表 2 条 -> 删除 204 -> 再查 404，走完整 CRUD 闭环。"""
    for i in (1, 2):                                  # 创建两条记录
        client.post("/documents", json={"title": f"d{i}", "filename": f"{i}.pdf"})
    r = client.get("/documents?limit=10")             # 列表
    assert len(r.json()) == 2                         # 条数正确
    d = client.delete("/documents/1")                 # 删除第一条
    assert d.status_code == 204 and d.content == b""  # 204 必须没有响应体
    assert client.get("/documents/1").status_code == 404  # 再查已不存在


def test_request_id_is_propagated(client):
    """透传 X-Request-ID：响应头、错误体、日志用的是同一个 ID。"""
    r = client.get("/health", headers={"X-Request-ID": "rid-from-gateway"})  # 上游注入 ID
    assert r.headers["X-Request-ID"] == "rid-from-gateway"  # 响应头回显
    e = client.get("/documents/999", headers={"X-Request-ID": "rid-from-gateway"})  # 失败路径
    assert e.json()["request_id"] == "rid-from-gateway"  # 错误体里也是同一个


def test_dependency_override_swaps_repo(client):
    """覆盖 get_repo 后视图自动用假实现；clear 后恢复真实仓储。"""
    app.dependency_overrides[get_repo] = lambda: FakeRepo()  # 换掉数据层
    r = client.get("/documents")                      # 走假实现
    assert r.json()[0]["id"] == 999                   # 证明覆盖生效
    app.dependency_overrides.clear()                  # 立刻恢复
    assert client.get("/documents").json() == []      # 真实仓储仍是空的


def test_unhandled_exception_returns_clean_500(client):
    """未预期异常 -> 500 + INTERNAL_ERROR，且响应体不含 Traceback / 路径 / 密钥。"""
    app.dependency_overrides[get_repo] = lambda: BoomRepo()  # 注入会抛错的假实现
    try:
        # Exception handler 挂在 ServerErrorMiddleware；默认 raise_server_exceptions=True 会重抛，
        # 所以这个用例显式关掉它，才能拿到「对外」的 500 响应体。
        with TestClient(app, raise_server_exceptions=False) as c:
            r = c.post("/documents", json={"title": "x", "filename": "a.pdf"})
        assert r.status_code == 500                   # 兜底 handler 生效
        body = r.json()                               # 统一错误结构
        assert body["code"] == "INTERNAL_ERROR"       # 业务码
        assert "Traceback" not in r.text and "kaboom" not in r.text  # 不泄露堆栈与内部文案
        assert body["request_id"] != "-"              # 链路 ID 仍在
    finally:
        app.dependency_overrides.clear()              # 无论成败都清理，防止污染后续用例


def test_chat_reuses_w2_client(client):
    """ /chat 直接复用 W2 的 AsyncLLMClient；测试里用 MockTransport 注入假上游。"""
    def fake_llm():                                   # 构造一个不联网的客户端
        return AsyncLLMClient(
            settings=Settings(_env_file=None, openai_api_key=SecretStr("sk-test-ABCD")),
            transport=httpx.MockTransport(lambda r: httpx.Response(200, json=OK)),
            retry_policy=dict(RETRY_POLICY, wait=wait_none()),  # 取消退避，测试不等待
        )

    app.dependency_overrides[get_llm] = fake_llm      # 覆盖 lifespan 里的真实客户端
    r = client.post("/chat", json={"question": "  hi  "},
                    headers={"X-Request-ID": "rid-chat"})  # 复用 W2 的 ChatRequest
    assert r.status_code == 200                       # 调用成功
    body = r.json()                                   # 复用 W2 的 ChatResponse 结构
    assert body["content"] == "pong"                  # 上游假响应
    assert body["request_id"] == "rid-chat"           # W2 客户端透传链路 ID
    assert body["usage"] == {"total_tokens": 7}       # token 用量透传
