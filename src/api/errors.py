"""统一错误处理：把三类异常都收敛成 {code, message, request_id, data}。

分层理由：HTTP 状态码说「谁的责任」（4xx 客户端 / 5xx 服务端），
业务码说「具体原因」，request_id 把响应与 W2 日志串成同一条链。
"""
from enum import Enum                               # 用枚举固定业务码，防止拼写错误
from fastapi import FastAPI, Request                 # app 用于注册 handler；Request 读 request_id
from fastapi import HTTPException as FastAPIHTTPException  # 视图里主动抛的异常类
from fastapi.exceptions import RequestValidationError      # 参数校验失败的异常类
from fastapi.responses import JSONResponse           # 直接返回 JSON，绕过默认 {"detail": ...}
from starlette.exceptions import HTTPException as StarletteHTTPException  # 含「路由不存在」的 404

from ..logging_conf import get_logger               # 复用 W2 的单行 JSON logger
from .schemas import ErrorResponse                  # 统一错误体，同时用于 /docs 的 responses 声明

log = get_logger("w3.errors")                       # 模块级 logger，按名字区分日志来源


class ErrorCode(str, Enum):                         # str + Enum：既能比较又能直接 JSON 序列化
    INVALID_PARAM = "INVALID_PARAM"                 # 422 参数校验失败
    DOC_NOT_FOUND = "DOC_NOT_FOUND"                 # 404 资源不存在
    RATE_LIMITED = "RATE_LIMITED"                   # 429 限流（W5 才真正实现）
    HTTP_ERROR = "HTTP_ERROR"                       # 其他 HTTP 异常的兜底业务码
    INTERNAL_ERROR = "INTERNAL_ERROR"               # 500 未预期异常


_STATUS_CODE = {                                    # HTTP 状态码 -> 业务码 的映射表
    404: ErrorCode.DOC_NOT_FOUND,                    # 找不到资源
    429: ErrorCode.RATE_LIMITED,                     # 触发限流
}


def _rid(request: Request) -> str:                  # 从 request.state 取链路 ID，取不到给 "-"
    return getattr(request.state, "request_id", "-")


def install_handlers(app: FastAPI) -> None:         # 集中注册，main.py 只调用一次
    """把三个 handler 挂到 app 上；路由代码完全不需要知道它们的存在。"""

    @app.exception_handler(RequestValidationError)             # 接管默认的 422 {"detail": [...]}
    async def on_validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [                                              # 只保留字段路径与原因，不回显输入原文
            {"loc": list(e.get("loc", [])), "msg": str(e.get("msg", ""))}
            for e in exc.errors()                               # pydantic v2 返回 dict 列表
        ]
        return JSONResponse(                                    # 用统一结构替换默认响应体
            status_code=422,                                    # 语义不变，仍是 422
            content=ErrorResponse(                              # 通过模型构造，保证字段齐全
                code=ErrorCode.INVALID_PARAM.value,             # .value 取字符串值
                message="参数校验失败",                          # 固定文案，调用方看 code 不看它
                request_id=_rid(request),                       # 与日志同源
                data={"errors": errors},                        # 字段级错误明细
            ).model_dump(mode="json"),                          # mode="json" 保证全部可序列化
        )

    @app.exception_handler(StarletteHTTPException)              # 接管 404 / 405 / 429 等框架异常
    @app.exception_handler(FastAPIHTTPException)                # fastapi.HTTPException 是它的子类，也要单独注册
    async def on_http(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = _STATUS_CODE.get(exc.status_code, ErrorCode.HTTP_ERROR)  # 查表，查不到用兜底码
        return JSONResponse(
            status_code=exc.status_code,                        # 保留原状态码语义（网关据此判断是否重试）
            content=ErrorResponse(
                code=code.value,
                message=str(exc.detail),                        # detail 是人类可读文案
                request_id=_rid(request),
            ).model_dump(mode="json"),
            headers=getattr(exc, "headers", None),              # 例如 429 的 Retry-After 必须透传
        )

    @app.exception_handler(Exception)                           # 最后一道兜底：任何未预期异常
    async def on_unhandled(request: Request, exc: Exception) -> JSONResponse:
        log.exception(                                          # .exception 自动带 exc_info=True 记完整堆栈
            "unhandled.error",
            extra={"request_id": _rid(request), "err_type": type(exc).__name__},
        )
        return JSONResponse(                                    # 对外只给通用信息，绝不泄露堆栈 / 路径 / 密钥
            status_code=500,
            content=ErrorResponse(
                code=ErrorCode.INTERNAL_ERROR.value,
                message="服务内部错误",
                request_id=_rid(request),
            ).model_dump(mode="json"),
        )
