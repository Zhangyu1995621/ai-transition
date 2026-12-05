"""依赖注入：把「从哪拿数据」从视图里抽出来，测试时才能整体替换。

FastAPI 的 Depends 是横切关注点的插槽：配置、仓储、当前用户、限流器都走这里。
测试用 app.dependency_overrides 换掉真实实现，就能不启动数据库测完整接口层。
"""
from typing import Annotated                         # 把「类型」和「Depends 声明」写在一起
from fastapi import Depends, Request                 # Depends 声明依赖；Request 读 app.state

from ..clients.base import AsyncLLMClient           # W2 的异步客户端，/chat 端点复用
from .repo import DocRepo, InMemoryDocRepo          # 契约 + W3 的内存占位实现

_repo = InMemoryDocRepo()                           # 模块级单例：进程内所有请求共享这一份数据


def get_repo() -> DocRepo:                           # 视图通过 Depends(get_repo) 拿仓储
    """W4 只要把这个函数换成 yield Session，视图层一行都不用改。"""
    return _repo                                     # 返回契约类型，隐藏具体实现


def reset_repo() -> None:                            # 测试夹具专用：清空数据，保证用例互不污染
    _repo._rows.clear()                              # 清空内存表
    _repo._next_id = 1                               # ID 从 1 重新开始


def get_request_id(request: Request) -> str:         # 需要链路 ID 的视图可直接注入
    return getattr(request.state, "request_id", "-")  # 中间件一定设过；兜底 "-" 便于独立调用


def get_llm(request: Request) -> AsyncLLMClient | None:
    """从 app.state 取 lifespan 创建的客户端；没配密钥时是 None，/chat 会返回 503。"""
    return getattr(request.app.state, "llm_client", None)


RepoDep = Annotated[DocRepo, Depends(get_repo)]       # 类型别名：视图参数写 repo: RepoDep 即可
RidDep = Annotated[str, Depends(get_request_id)]      # 同上，避免每个视图重复写 Depends(...)
LlmDep = Annotated[AsyncLLMClient | None, Depends(get_llm)]  # /chat 用它，测试可整体覆盖
