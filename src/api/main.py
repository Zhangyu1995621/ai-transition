"""W3 应用入口：把 app、中间件、异常处理、lifespan 与全部路由组装起来。

这一层只做「接线」：不含业务规则、不碰存储细节，所有脏活都委托给 deps / repo / errors。
"""
from contextlib import asynccontextmanager            # 把 async 生成器变成生命周期上下文管理器
from fastapi import FastAPI, HTTPException, Query      # 框架核心：应用、异常、查询参数约束
from fastapi import Response, status                   # 直接构造响应；status 提供 HTTP_* 常量

from ..clients.base import AsyncLLMClient             # W2 客户端：证明前一周的地基不用重做
from ..logging_conf import get_logger                 # W2 的单行 JSON 日志
from ..schemas import ChatRequest, ChatResponse       # W2 的请求 / 响应模型原样复用
from .deps import LlmDep, RepoDep, RidDep             # 三个依赖的类型别名
from .errors import install_handlers                  # 统一异常处理器注册函数
from .middleware import request_id_middleware         # request_id 中间件实现
from .schemas import DocumentCreate, DocumentOut, ErrorResponse  # W3 的入参 / 出参 / 错误模型

log = get_logger("w3.main")                           # 模块级 JSON logger，按 __name__ 区分来源


@asynccontextmanager                                  # 声明「启动前 / 关闭后」各跑一段逻辑
async def lifespan(app: FastAPI):                     # FastAPI 在启动与关闭时各进入一次
    """startup 建客户端，shutdown 关连接池；没有 .env 也不让服务起不来。"""
    client: AsyncLLMClient | None = None              # 默认禁用 /chat，避免无密钥时直接崩
    try:
        client = AsyncLLMClient()                     # 复用 W2：内部读 Settings、建连接池与信号量
    except Exception as exc:                          # CI / 无 .env 环境会抛 ValidationError
        log.warning("llm.disabled", extra={"err_type": type(exc).__name__})  # 只记异常类型，不记密钥
    app.state.llm_client = client                     # 挂到 state：get_llm 依赖从这里取
    yield                                             # 应用在此处对外提供服务
    if client is not None:                            # 关闭阶段：只有创建成功才需要释放
        await client.aclose()                         # 关闭连接池，避免进程退出时的连接警告


app = FastAPI(                                        # 构造 ASGI 应用对象
    title="文档服务",                                  # 显示在 /docs 顶部，也是 OpenAPI 的 info.title
    version="0.1.0",                                  # 与 W3 产出 tag 对齐
    description="W3：路由 / 参数校验 / 依赖注入 / 统一错误码 / 自动 OpenAPI",
    lifespan=lifespan,                                # 挂载生命周期（替代已废弃的 on_event）
)

# 等价于在 middleware.py 的函数上写 @app.middleware("http")；这里显式注册以保持分层
app.middleware("http")(request_id_middleware)          # 洋葱模型：这一层包住所有请求与响应
install_handlers(app)                                  # 注册 422 / HTTPException / 兜底三类 handler


@app.get("/health", tags=["meta"], summary="健康检查")  # 容器与网关探活用，永远不查数据库
async def health() -> dict:
    """只报告进程活着；W6 再加区分依赖状态的 readiness。"""
    return {"status": "ok"}                           # 200 + 最小 JSON，便于探针判断


@app.post(                                             # 创建文档：REST 里用 POST + 201
    "/documents",
    response_model=DocumentOut,                        # 按出参模型过滤并序列化，内部字段不会泄露
    status_code=status.HTTP_201_CREATED,               # 创建成功用 201 而不是 200
    tags=["documents"],                                # /docs 里按标签分组
    summary="创建文档",                                 # 接口摘要，前端能直接看懂
    responses={422: {"model": ErrorResponse}},         # 让自动文档里也能看到失败长什么样
)
async def create_doc(body: DocumentCreate, repo: RepoDep, response: Response) -> dict:
    row = repo.create(body)                            # 委托仓储层，视图完全不碰存储细节
    response.headers["Location"] = f"/documents/{row['id']}"  # 201 带 Location 是 REST 惯例
    return row                                         # 返回 dict（含 internal_note），会被出参模型过滤


@app.get(                                              # 文档列表
    "/documents",
    response_model=list[DocumentOut],                   # 列表也要声明元素类型，OpenAPI 才准确
    tags=["documents"],
    summary="文档列表",
    responses={422: {"model": ErrorResponse}},          # limit 越界会在 /docs 里可见
)
async def list_docs(repo: RepoDep, limit: int = Query(10, ge=1, le=100)) -> list[dict]:
    """limit 的约束写在声明里：limit=0 / 101 会在进入函数体前就被 422 拦下。"""
    return repo.list(limit)                            # 视图只负责转调，不做分页逻辑


@app.get(                                              # 按 ID 查单条
    "/documents/{doc_id}",
    response_model=DocumentOut,
    tags=["documents"],
    summary="按 ID 查文档",
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def get_doc(doc_id: int, repo: RepoDep) -> dict:
    """路径参数声明为 int：传 /documents/abc 会直接 422，不会进到函数体。"""
    row = repo.get(doc_id)                             # 找不到时仓储返回 None
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "文档不存在")  # 交给统一 handler 映射业务码
    return row                                         # 命中则按出参模型序列化


@app.delete(                                           # 删除文档
    "/documents/{doc_id}",
    status_code=status.HTTP_204_NO_CONTENT,            # 204 语义：成功且「没有响应体」
    tags=["documents"],
    summary="删除文档",
    responses={404: {"model": ErrorResponse}},
)
async def delete_doc(doc_id: int, repo: RepoDep) -> Response:
    if not repo.delete(doc_id):                        # 仓储返回 False 说明 ID 不存在
        raise HTTPException(status.HTTP_404_NOT_FOUND, "文档不存在")
    return Response(status_code=status.HTTP_204_NO_CONTENT)  # 显式返回空 body 的响应


@app.post(                                             # 可选增强：证明 W2 的地基能直接套 HTTP 壳
    "/chat",
    response_model=ChatResponse,                        # 直接复用 W2 的响应模型
    tags=["llm"],
    summary="对话（复用 W2 客户端）",
)
async def chat(body: ChatRequest, rid: RidDep, llm: LlmDep) -> ChatResponse:
    """W2 的 ChatRequest / ChatResponse / AsyncLLMClient 原样复用，无需重写校验与重试。"""
    if llm is None:                                    # lifespan 没建好客户端时优雅降级
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "模型客户端未就绪")
    return await llm.post_chat(body, rid=rid)          # 复用 W2 的超时 / 重试 / 限流 / 结构化日志
