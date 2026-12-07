from typing import Any

from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.retrievers import BaseRetriever
from pydantic import ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.constants import DEFAULT_TOP_K
from app.enums import EmbeddingTaskType
from app.models.document_chunk import DocumentChunk
from app.services.embeddings import generate_embedding


class PgVectorDocumentRetriever(BaseRetriever):
    """LangChain BaseRetriever backed by PostgreSQL + pgvector DocumentChunk records."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    db: Session
    document_id: int
    top_k: int = DEFAULT_TOP_K
    embeddings: Embeddings | None = None

    def _get_relevant_documents(
        self,
        query: str,
        *,
        run_manager: CallbackManagerForRetrieverRun,
    ) -> list[Document]:
        if not query or not query.strip():
            return []

        if self.top_k <= 0:
            raise ValueError("top_k must be greater than 0")

        if self.embeddings is not None:
            query_embedding = self.embeddings.embed_query(query)
        else:
            query_embedding = generate_embedding(
                query,
                task_type=EmbeddingTaskType.RETRIEVAL_QUERY,
            )

        distance_expr = DocumentChunk.embedding.cosine_distance(query_embedding).label(
            "distance"
        )
        statement = (
            select(DocumentChunk, distance_expr)
            .where(DocumentChunk.document_id == self.document_id)
            .order_by(distance_expr)
            .limit(self.top_k)
        )

        rows: list[Any] = list(self.db.execute(statement).all())
        documents: list[Document] = []

        for chunk, distance in rows:
            documents.append(
                Document(
                    page_content=chunk.content,
                    metadata={
                        "chunk_id": chunk.id,
                        "document_id": chunk.document_id,
                        "page_number": chunk.page_number,
                        "chunk_index": chunk.chunk_index,
                        "distance": float(distance) if distance is not None else None,
                    },
                )
            )

        return documents


def retrieve_documents(
    db: Session,
    document_id: int,
    question: str,
    top_k: int = DEFAULT_TOP_K,
    embeddings: Embeddings | None = None,
) -> list[Document]:
    """Retrieve the most relevant LangChain Documents for a single uploaded PDF."""
    retriever = PgVectorDocumentRetriever(
        db=db,
        document_id=document_id,
        top_k=top_k,
        embeddings=embeddings,
    )
    return retriever.invoke(question)


def retrieve_chunks(
    db: Session,
    document_id: int,
    question: str,
    top_k: int = DEFAULT_TOP_K,
) -> list[DocumentChunk]:
    """
    Retrieve the most relevant DocumentChunk ORM rows from one document.

    Retrieval is ALWAYS restricted by document_id.
    """
    if not question or not question.strip():
        return []

    if top_k <= 0:
        raise ValueError("top_k must be greater than 0")

    query_embedding = generate_embedding(
        question,
        task_type=EmbeddingTaskType.RETRIEVAL_QUERY,
    )

    statement = (
        select(DocumentChunk)
        .where(DocumentChunk.document_id == document_id)
        .order_by(DocumentChunk.embedding.cosine_distance(query_embedding))
        .limit(top_k)
    )

    result = db.execute(statement)
    return list(result.scalars().all())
