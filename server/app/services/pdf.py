import pymupdf
from langchain_core.documents import Document


def extract_documents_from_pdf(file_path: str) -> list[Document]:
    """
    Extract text from a PDF as LangChain Document objects while preserving page numbers.
    """
    documents: list[Document] = []
    try:
        pdf = pymupdf.open(file_path)
    except Exception as exc:
        raise ValueError("Invalid or corrupted PDF file.") from exc

    try:
        if pdf.needs_pass:
            raise ValueError("Password-protected PDFs are not supported.")

        for page_number, page in enumerate(pdf, start=1):
            content = page.get_text("text").strip()
            if not content:
                continue

            documents.append(
                Document(
                    page_content=content,
                    metadata={
                        "page_number": page_number,
                        "source": file_path,
                    },
                )
            )
    finally:
        pdf.close()

    return documents


def extract_text_from_pdf(file_path: str) -> list[dict]:
    """
    Extract text from a PDF while preserving page numbers.

    Returns:
        [
            {
                "page_number": 1,
                "content": "..."
            },
            ...
        ]
    """
    documents = extract_documents_from_pdf(file_path)
    return [
        {
            "page_number": doc.metadata["page_number"],
            "content": doc.page_content,
        }
        for doc in documents
    ]
