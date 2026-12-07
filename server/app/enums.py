from enum import Enum


class EmbeddingTaskType(str, Enum):
    """Supported Gemini embedding task types."""

    RETRIEVAL_QUERY = "RETRIEVAL_QUERY"
    RETRIEVAL_DOCUMENT = "RETRIEVAL_DOCUMENT"


class RagGraphNode(str, Enum):
    """Node names in the LangGraph RAG workflow."""

    CONTEXTUALIZE_QUERY = "contextualize_query"
    RETRIEVE = "retrieve"
    GRADE_DOCUMENTS = "grade_documents"
    REWRITE_FOR_RETRY = "rewrite_for_retry"
    GENERATE = "generate"
    FALLBACK = "fallback"
