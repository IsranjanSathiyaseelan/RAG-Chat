import os
from functools import lru_cache

from dotenv import load_dotenv
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from app.constants import DEFAULT_EMBEDDING_MODEL, EMBEDDING_DIMENSION
from app.enums import EmbeddingTaskType

load_dotenv()

EMBEDDING_MODEL = os.getenv("GEMINI_EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL)


def _get_api_key() -> str:
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured")
    return api_key


@lru_cache(maxsize=4)
def get_embeddings_model(
    task_type: EmbeddingTaskType | str | None = None,
) -> GoogleGenerativeAIEmbeddings:
    """Return a cached LangChain GoogleGenerativeAIEmbeddings instance."""
    resolved_task = (
        task_type.value if isinstance(task_type, EmbeddingTaskType) else task_type
    )
    return GoogleGenerativeAIEmbeddings(
        model=EMBEDDING_MODEL,
        api_key=_get_api_key(),
        output_dimensionality=EMBEDDING_DIMENSION,
        task_type=resolved_task,
    )


def _validate_dimension(embedding: list[float]) -> list[float]:
    if len(embedding) != EMBEDDING_DIMENSION:
        raise RuntimeError(
            f"Expected {EMBEDDING_DIMENSION} dimensions, got {len(embedding)}"
        )
    return embedding


def generate_embedding(
    text: str,
    task_type: EmbeddingTaskType | str = EmbeddingTaskType.RETRIEVAL_QUERY,
) -> list[float]:
    """Generate a 768-dimensional embedding vector using LangChain."""
    if not text or not text.strip():
        raise ValueError("Cannot generate embedding for empty text")

    embeddings_model = get_embeddings_model(task_type=task_type)
    embedding = embeddings_model.embed_query(
        text,
        output_dimensionality=EMBEDDING_DIMENSION,
    )
    if not embedding:
        raise RuntimeError("Gemini returned no embeddings")

    return _validate_dimension(embedding)


def generate_embeddings(
    texts: list[str],
    task_type: EmbeddingTaskType | str = EmbeddingTaskType.RETRIEVAL_DOCUMENT,
) -> list[list[float]]:
    """Batch-generate 768-dimensional embeddings using LangChain."""
    if not texts:
        return []

    if any(not text or not text.strip() for text in texts):
        raise ValueError("Cannot generate embedding for empty text")

    embeddings_model = get_embeddings_model(task_type=task_type)
    vectors = embeddings_model.embed_documents(
        texts,
        output_dimensionality=EMBEDDING_DIMENSION,
    )
    if len(vectors) != len(texts):
        raise RuntimeError(
            f"Expected {len(texts)} embeddings, got {len(vectors)}"
        )

    return [_validate_dimension(vec) for vec in vectors]
