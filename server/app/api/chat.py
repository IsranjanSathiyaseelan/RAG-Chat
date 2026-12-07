import logging
from datetime import timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.chat import ChatMessage
from app.models.document_chunk import DocumentChunk
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.rag_graph import run_rag_chat

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/chat",
    tags=["Chat"],
)


@router.post("", response_model=ChatResponse)
def chat(
    request: ChatRequest,
    db: Session = Depends(get_db),
):
    """
    Ask a question about a specific PDF document using the LangGraph RAG workflow.
    """
    if not request.question.strip():
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty.",
        )

    try:
        # Verify that the document contains chunks
        chunk_exists = (
            db.query(DocumentChunk.id)
            .filter(DocumentChunk.document_id == request.document_id)
            .first()
        )

        if not chunk_exists:
            raise HTTPException(
                status_code=404,
                detail="Document not found or has no processed content.",
            )

        # Run LangGraph RAG pipeline (query contextualization, pgvector retrieval,
        # relevance grading with retry loop, and grounded generation)
        result = run_rag_chat(
            db=db,
            document_id=request.document_id,
            question=request.question,
            top_k=request.top_k,
        )

        # Persist conversation to database
        try:
            chat_record = ChatMessage(
                document_id=request.document_id,
                question=request.question,
                answer=result["answer"],
            )
            db.add(chat_record)
            db.commit()
        except Exception as db_err:
            db.rollback()
            logger.error("Failed to persist chat message (%s)", type(db_err).__name__)

        return {
            "answer": result["answer"],
            "references": result["references"],
            "usage": result["usage"],
        }

    except HTTPException:
        raise

    except Exception as exc:
        logger.error("Chat failed (%s)", type(exc).__name__)

        raise HTTPException(
            status_code=500,
            detail="Unable to generate an answer at this time.",
        ) from None


@router.get("/{document_id}")
def get_chat_history(
    document_id: int,
    db: Session = Depends(get_db),
):
    """
    Get all previous chat messages for a specific document.
    """
    messages = (
        db.query(ChatMessage)
        .filter(ChatMessage.document_id == document_id)
        .order_by(ChatMessage.created_at.asc(), ChatMessage.id.asc())
        .all()
    )

    return [
        {
            "id": message.id,
            "document_id": message.document_id,
            "question": message.question,
            "answer": message.answer,
            "created_at": (
                message.created_at.replace(tzinfo=timezone.utc).isoformat()
                if message.created_at else None
            ),
        }
        for message in messages
    ]
