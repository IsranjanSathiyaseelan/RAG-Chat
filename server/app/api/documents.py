import os
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.constants import (
    DEFAULT_UPLOAD_DIR,
    MAX_FILE_SIZE,
    PDF_CONTENT_TYPE,
    UPLOAD_READ_CHUNK_SIZE,
)
from app.db.database import get_db
from app.enums import EmbeddingTaskType
from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.services.chunking import split_pdf_documents
from app.services.embeddings import generate_embeddings
from app.services.pdf import extract_documents_from_pdf

router = APIRouter(
    prefix="/api/documents",
    tags=["Documents"],
)

UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", DEFAULT_UPLOAD_DIR))
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

_ALLOWED_PDF_CONTENT_TYPES = {
    PDF_CONTENT_TYPE,
    "application/x-pdf",
    "application/octet-stream",
    "",
}


@router.post("/upload")
def upload_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """
    Upload a PDF, split it with LangChain, batch-embed chunks, and store in pgvector.
    """
    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="A valid filename is required.",
        )

    safe_filename = Path(file.filename).name
    if not safe_filename:
        raise HTTPException(
            status_code=400,
            detail="A valid filename is required.",
        )

    is_pdf_mime = file.content_type == PDF_CONTENT_TYPE
    is_pdf_extension = safe_filename.lower().endswith(".pdf")
    if not is_pdf_mime and not (
        is_pdf_extension and (file.content_type or "") in _ALLOWED_PDF_CONTENT_TYPES
    ):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are allowed.",
        )

    file_path = UPLOAD_DIR / f"{uuid.uuid4().hex}_{safe_filename}"

    try:
        file_size = 0
        header_checked = False
        with open(file_path, "wb") as buffer:
            while True:
                chunk = file.file.read(UPLOAD_READ_CHUNK_SIZE)
                if not chunk:
                    break

                if not header_checked:
                    header_checked = True
                    if not chunk.lstrip().startswith(b"%PDF-"):
                        raise HTTPException(
                            status_code=400,
                            detail="Only valid PDF files are allowed.",
                        )

                file_size += len(chunk)
                if file_size > MAX_FILE_SIZE:
                    raise HTTPException(
                        status_code=413,
                        detail="PDF file is too large. Maximum size is 10 MB.",
                    )

                buffer.write(chunk)

        if file_size == 0:
            raise HTTPException(
                status_code=400,
                detail="Uploaded PDF file is empty.",
            )

        # Extract PDF pages as LangChain Documents
        try:
            pages = extract_documents_from_pdf(str(file_path))
        except ValueError as pdf_err:
            raise HTTPException(
                status_code=400,
                detail=str(pdf_err),
            ) from pdf_err

        if not pages:
            raise HTTPException(
                status_code=400,
                detail="Could not extract text from the PDF.",
            )

        # Split pages using LangChain RecursiveCharacterTextSplitter
        chunk_docs = split_pdf_documents(pages)
        if not chunk_docs:
            raise HTTPException(
                status_code=400,
                detail="No text chunks could be created from the PDF.",
            )

        # Batch-generate embeddings with LangChain GoogleGenerativeAIEmbeddings
        embeddings = generate_embeddings(
            [doc.page_content for doc in chunk_docs],
            task_type=EmbeddingTaskType.RETRIEVAL_DOCUMENT,
        )

        # Persist Document and its DocumentChunk rows atomically
        document = Document(filename=safe_filename)
        db.add(document)
        db.flush()

        for doc, embedding in zip(chunk_docs, embeddings):
            document_chunk = DocumentChunk(
                document_id=document.id,
                page_number=doc.metadata["page_number"],
                chunk_index=doc.metadata["chunk_index"],
                content=doc.page_content,
                embedding=embedding,
            )
            db.add(document_chunk)

        db.commit()
        db.refresh(document)

        return {
            "message": "PDF uploaded successfully.",
            "document_id": document.id,
            "filename": document.filename,
            "pages": len(pages),
            "chunks": len(chunk_docs),
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to process the PDF.",
        ) from exc

    finally:
        if file_path.exists():
            try:
                file_path.unlink()
            except OSError:
                pass


@router.get("")
def get_documents(
    db: Session = Depends(get_db),
):
    rows = (
        db.query(
            Document.id,
            Document.filename,
            func.count(func.distinct(DocumentChunk.page_number)).label("pages"),
            func.count(DocumentChunk.id).label("chunks"),
        )
        .outerjoin(DocumentChunk, DocumentChunk.document_id == Document.id)
        .group_by(Document.id, Document.filename)
        .order_by(Document.id.desc())
        .all()
    )

    return [
        {
            "document_id": row.id,
            "filename": row.filename,
            "pages": int(row.pages or 0),
            "chunks": int(row.chunks or 0),
        }
        for row in rows
    ]


@router.delete("/{document_id}")
def delete_document(
    document_id: int,
    db: Session = Depends(get_db),
):
    """
    Delete a document and its associated chunks, embeddings, and chat messages.
    """
    document = (
        db.query(Document)
        .filter(Document.id == document_id)
        .first()
    )

    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found.",
        )

    try:
        safe_name = Path(document.filename).name
        db.delete(document)
        db.commit()

        if safe_name:
            file_path = UPLOAD_DIR / safe_name
            if file_path.exists():
                try:
                    file_path.unlink()
                except OSError:
                    pass

        return {
            "message": "Document deleted successfully.",
            "document_id": document_id,
        }
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to delete the document.",
        ) from exc
