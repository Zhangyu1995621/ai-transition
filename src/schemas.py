from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)

    @field_validator("question")
    @classmethod
    def strip_and_reject_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("question 不能全是空白")
        return v


class ChatResponse(BaseModel):
    request_id: str
    model: str
    content: str
    latency_ms: float
    usage: dict = Field(default_factory=dict)
