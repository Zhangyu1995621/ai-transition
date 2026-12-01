from dataclasses import dataclass, field

@dataclass(frozen=True)
class Document:
    id: int
    title: str
    tags: list[str] = field(default_factory=list)
