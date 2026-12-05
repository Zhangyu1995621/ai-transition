"""request_id 中间件：把 W2 的 ContextVar 从「函数内部」提升到「整个 HTTP 请求」。

W2 里靠 bind_request_id(rid) 手动包住一次调用；W3 用中间件给每个请求自动包一层，
业务代码一行都不用改，日志里就自动带上同一个 ID。
"""
from uuid import uuid4                               # 生成 32 位十六进制随机 ID
from fastapi import Request                           # 请求对象的类型注解
from starlette.responses import Response              # call_next 的返回值类型

from ..logging_conf import bind_request_id            # 复用 W2 的 set / reset 上下文管理器


async def request_id_middleware(request: Request, call_next) -> Response:
    """每个请求一个 ID：有 X-Request-ID 就透传（上游网关已分配），没有就新生成。"""

    rid = request.headers.get("X-Request-ID") or uuid4().hex  # 优先沿用外部 ID，便于跨服务串联
    request.state.request_id = rid                   # 存到 state：异常处理器读它，不依赖 ContextVar 传播
    with bind_request_id(rid):                      # 绑定 ContextVar：W2 的 JSON 日志自动带这个 ID
        response = await call_next(request)          # 继续走路由；内层异常已被 handler 转成响应
    response.headers["X-Request-ID"] = rid           # 回写响应头，方便调用方 / 网关 / 压测脚本对联
    return response                                  # 洋葱模型：这一层在外，能包住所有响应
