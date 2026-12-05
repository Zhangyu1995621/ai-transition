"""仓储层：W3 用内存 dict 占位，W4 会换成 SQLAlchemy 实现。

为什么要 Protocol：视图只依赖「能 create/get/list/delete」这个契约，
不关心背后是 dict、Postgres 还是测试假实现，换实现时视图一行不改。
"""
from datetime import datetime, timezone            # 生成 created_at；带 UTC 时区避免服务器时区歧义
from typing import Protocol                        # 结构化接口：不用继承，按方法签名匹配

from .schemas import DocumentCreate                # 复用请求模型作为仓储入参的类型


class DocRepo(Protocol):                           # 契约：视图层能看到的最小方法集合
    """W4 写 SQLAlchemyDocRepo 时只要方法签名一致，Depends 注入处无需改动。"""

    def create(self, body: DocumentCreate) -> dict:  # 新建一条，返回完整行（含内部字段）
        ...

    def get(self, doc_id: int) -> dict | None:      # 按 ID 查，找不到返回 None
        ...

    def list(self, limit: int) -> list[dict]:       # 分页列表，最多返回 limit 条
        ...

    def delete(self, doc_id: int) -> bool:          # 删除成功 True，不存在 False
        ...


class InMemoryDocRepo:                             # 占位实现：进程重启数据就清空
    """刻意塞一个 internal_note，用来证明 response_model 会把它过滤掉。"""

    def __init__(self) -> None:                     # 构造时初始化两块私有状态
        self._rows: dict[int, dict] = {}            # 主键 -> 行数据的内存表
        self._next_id: int = 1                      # 自增 ID 计数器

    def create(self, body: DocumentCreate) -> dict:
        doc_id = self._next_id                      # 取当前 ID
        self._next_id += 1                          # 计数器 +1，保证主键不重复
        row = {                                     # 组装一行「数据库记录」
            "id": doc_id,                           # 主键
            "title": body.title,                    # 来自请求体，已被 pydantic 校验过
            "filename": body.filename,              # 来自请求体
            "created_at": datetime.now(timezone.utc),  # UTC 时间戳
            "internal_note": "仅内部可见",           # 内部字段：DocumentOut 没声明它
        }
        self._rows[doc_id] = row                    # 写入内存表
        return row                                   # 返回 dict，等 response_model 过滤

    def get(self, doc_id: int) -> dict | None:
        return self._rows.get(doc_id)                # dict.get 找不到自然返回 None

    def list(self, limit: int) -> list[dict]:
        keys = sorted(self._rows)[:limit]            # 按 ID 升序，取前 limit 个键
        return [self._rows[k] for k in keys]         # 组装成行列表返回

    def delete(self, doc_id: int) -> bool:
        if doc_id not in self._rows:                 # 不存在：明确返回 False
            return False
        del self._rows[doc_id]                       # 存在：从内存表移除
        return True                                  # 告诉视图删除成功
