from dataclasses import FrozenInstanceError

import pytest

from src.basics.errors import ParseError, parse_header
from src.basics.models import Document
from src.basics.utils import chunk, clean_fields, tracked_open, word_count


def test_dataclass_tags_are_isolated():
    a, b = Document(1, "a"), Document(2, "b")
    a.tags.append("x")
    assert b.tags == [] and a.tags is not b.tags


def test_frozen_rejects_assignment():
    a = Document(1, "a")
    with pytest.raises(FrozenInstanceError):
        a.title = "changed"


@pytest.mark.parametrize(
    "items,size,expected",
    [
        (["a", "b", "c", "d", "e"], 2, [["a", "b"], ["c", "d"], ["e"]]),
        ([], 3, []),
    ],
)
def test_chunk(items, size, expected):
    assert list(chunk(items, size)) == expected


def test_chunk_rejects_zero_size():
    with pytest.raises(ValueError):
        list(chunk(["a"], 0))


def test_comprehension_cleanup():
    rows = [{"title": "  hi  ", "empty": "   "}, {"x": " ok "}]
    assert clean_fields(rows) == [{"title": "hi"}, {"x": "ok"}]


def test_with_releases_handle_on_exception(tmp_path):
    p = tmp_path / "a.txt"
    p.write_text("hello", encoding="utf-8")
    state = {"closed": False}
    with pytest.raises(RuntimeError):
        with tracked_open(str(p), state):
            raise RuntimeError("boom")
    assert state["closed"] is True


def test_exception_chain_keeps_cause():
    with pytest.raises(ParseError) as info:
        parse_header(b"")
    assert isinstance(info.value.__cause__, IndexError)


def test_typed_function_returns_annotated_value():
    assert word_count("a b  c") == 3
    assert word_count.__annotations__["return"] is int


class BadDocument:
    def __init__(self, id: int, title: str, tags: list = []):
        self.id, self.title, self.tags = id, title, tags


def test_shared_mutable_default_trap():
    d1, d2 = BadDocument(1, "a"), BadDocument(2, "b")
    d1.tags.append("x")
    assert d1.tags is d2.tags and d2.tags == ["x"]
