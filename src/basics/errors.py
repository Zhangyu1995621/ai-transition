class ParseError(Exception):
    """文档解析失败时抛出的领域异常。"""


def parse_header(raw: bytes) -> str:
    """取第一行；底层失败统一包装成 ParseError 并保留异常链。"""
    try:
        return raw.decode("utf-8").splitlines()[0]
    except (UnicodeDecodeError, IndexError) as e:
        raise ParseError("bad pdf") from e
