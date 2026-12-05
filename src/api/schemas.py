"""W3 请求 / 响应模型：所有跨 HTTP 边界的数据都在这里声明。

为什么单独一个文件：路由只负责「接请求、返响应」，模型负责「数据长什么样」。
W4 换数据库、W5 加鉴权时，改动集中在这里，不会散落到每个视图函数。
"""
from datetime import datetime                      # 标准库：created_at 字段的类型
from pydantic import BaseModel, ConfigDict, Field  # pydantic v2：声明式校验的基类与工具


class DocumentCreate(BaseModel):                    # 请求体模型：POST /documents 的入参
    """创建文档时客户端必须提供的字段；缺字段 / 类型错 / 越界都由 pydantic 拦截。"""

    title: str = Field(                             # 标题：必填字符串
        min_length=1,                              # 至少 1 字符，空串直接 422
        max_length=200,                            # 上限 200，防超长输入打爆日志
        description="文档标题",                     # 会写进 /openapi.json，前端能直接看到
    )
    filename: str = Field(                          # 原始文件名：必填
        min_length=1,                              # 不允许空串
        max_length=255,                            # 上限 255，对齐常见文件系统长度
        description="原始文件名",                   # 同样进入自动文档
    )
    tags: list[str] = Field(                        # 标签列表：可选
        default_factory=list,                       # 每个实例新建列表，避开可变默认值陷阱
        description="标签列表",                     # 文档说明
    )


class DocumentOut(BaseModel):                       # 响应模型：对外「能看到的」字段
    """刻意不含内部字段，用来验证 response_model 的出参过滤能力。"""

    id: int                                         # 自增主键，由仓储层分配
    title: str                                      # 与入参同名，但以服务端存储为准
    filename: str                                   # 原始文件名
    created_at: datetime                            # datetime 会自动序列化成 ISO 8601 字符串
    model_config = ConfigDict(from_attributes=True) # 允许从对象属性构造，W4 接 ORM 时零改动

    # 注意：仓储返回的 dict 里还有 internal_note，但这里没声明，
    # 所以 FastAPI 按本模型序列化时会把它丢掉 —— 这就是「出参过滤」。


class ErrorResponse(BaseModel):                     # 统一错误响应体
    """所有失败路径（422 / 404 / 429 / 500）都返回这一种 JSON 结构。"""

    code: str                                       # 业务码：调用方据此程序化分支
    message: str                                    # 人类可读文案，不用于逻辑判断
    request_id: str                                 # 与 W2 结构化日志里的链路 ID 同源
    data: dict | None = None                        # 可选补充信息，如字段级校验错误
