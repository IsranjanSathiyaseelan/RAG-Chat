from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.constants import (
    CHUNK_SEPARATORS,
    DEFAULT_CHUNK_OVERLAP,
    DEFAULT_CHUNK_SIZE,
)


def _build_splitter(
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> RecursiveCharacterTextSplitter:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than 0")

    if chunk_overlap < 0:
        raise ValueError("chunk_overlap cannot be negative")

    if chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be smaller than chunk_size")

    return RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        length_function=len,
        separators=CHUNK_SEPARATORS,
    )


def chunk_text(
    text: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[str]:
    """
    Split text into overlapping chunks using LangChain's RecursiveCharacterTextSplitter.
    """
    if not text.strip():
        return []

    splitter = _build_splitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    return [chunk.strip() for chunk in splitter.split_text(text) if chunk.strip()]


def split_pdf_documents(
    pages: list[Document],
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[Document]:
    """
    Split LangChain page Documents into chunk Documents while preserving page_number
    and assigning sequential chunk_index metadata.
    """
    if not pages:
        return []

    splitter = _build_splitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    split_docs = splitter.split_documents(pages)

    chunks: list[Document] = []
    chunk_index = 0

    for doc in split_docs:
        content = doc.page_content.strip()
        if not content:
            continue

        metadata = dict(doc.metadata)
        metadata["chunk_index"] = chunk_index
        chunks.append(Document(page_content=content, metadata=metadata))
        chunk_index += 1

    return chunks


def create_document_chunks(
    pages: list[dict],
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[dict]:
    """
    Create chunks while preserving the original PDF page number.

    Returns:
        [
            {
                "page_number": 1,
                "chunk_index": 0,
                "content": "..."
            },
            ...
        ]
    """
    lc_pages = [
        Document(
            page_content=page["content"],
            metadata={"page_number": page["page_number"]},
        )
        for page in pages
        if page.get("content", "").strip()
    ]

    split_docs = split_pdf_documents(
        lc_pages,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )

    return [
        {
            "page_number": doc.metadata["page_number"],
            "chunk_index": doc.metadata["chunk_index"],
            "content": doc.page_content,
        }
        for doc in split_docs
    ]
