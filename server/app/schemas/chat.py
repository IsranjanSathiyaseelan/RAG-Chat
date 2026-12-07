from pydantic import BaseModel, Field

from app.constants import DEFAULT_TOP_K, MAX_TOP_K, MIN_TOP_K


class ChatRequest(BaseModel):
    document_id: int
    question: str = Field(..., min_length=1)
    top_k: int = Field(default=DEFAULT_TOP_K, ge=MIN_TOP_K, le=MAX_TOP_K)


class ReferenceItem(BaseModel):
    chunk_id: int | None = None
    page_number: int | None = None
    source_text: str


class TokenUsage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0


class ChatResponse(BaseModel):
    answer: str
    references: list[ReferenceItem]
    usage: TokenUsage
