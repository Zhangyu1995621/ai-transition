from contextlib import contextmanager
from typing import Iterator


def chunk(items: list[str], size: int) -> Iterator[list[str]]:
    """惰性切块：每次 yield 一段，不一次性构造完整结果。"""
    if size < 1:
        raise ValueError("size must be >= 1")
    for i in range(0, len(items), size):
        yield items[i:i + size]


def clean_fields(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    """用推导式清洗：去首尾空格、丢掉空值字段。"""
    return [
        {k: v.strip() for k, v in row.items() if v and v.strip()}
        for row in rows
    ]


def word_count(text: str) -> int:
    """带类型注解的普通函数，返回值类型由 mypy 检查。"""
    return len([w for w in text.split() if w])


@contextmanager
def tracked_open(path: str, state: dict[str, bool]) -> Iterator[object]:
    """用生成器简写上下文管理器，演示 with 的 finally 清理。"""
    handle = open(path, "r", encoding="utf-8")
    try:
        yield handle
    finally:
        handle.close()
        state["closed"] = True
