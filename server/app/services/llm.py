import os
from functools import lru_cache
from typing import Any

from dotenv import load_dotenv
from langchain_core.documents import Document
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_google_genai import ChatGoogleGenerativeAI

from app.constants import (
    DEFAULT_LLM_MAX_RETRIES,
    DEFAULT_LLM_TEMPERATURE,
    DEFAULT_MODEL_NAME,
    NOT_FOUND_MESSAGE,
    SYSTEM_INSTRUCTION,
)

load_dotenv()

MODEL_NAME = os.getenv("GEMINI_MODEL", DEFAULT_MODEL_NAME)


def _get_api_key() -> str:
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured")
    return api_key


@lru_cache(maxsize=4)
def get_chat_model(
    temperature: float = DEFAULT_LLM_TEMPERATURE,
) -> ChatGoogleGenerativeAI:
    """Return a cached LangChain ChatGoogleGenerativeAI instance."""
    return ChatGoogleGenerativeAI(
        model=MODEL_NAME,
        google_api_key=_get_api_key(),
        temperature=temperature,
        max_retries=DEFAULT_LLM_MAX_RETRIES,
    )


def empty_usage() -> dict[str, int]:
    """Return a zeroed token usage summary."""
    return {
        "input_tokens": 0,
        "output_tokens": 0,
        "total_tokens": 0,
    }


def extract_token_usage(message: Any) -> dict[str, int]:
    """Extract normalized token counts from a LangChain AIMessage."""
    usage = getattr(message, "usage_metadata", None)
    if not usage:
        return empty_usage()

    if isinstance(usage, dict):
        input_tokens = int(usage.get("input_tokens") or 0)
        output_tokens = int(usage.get("output_tokens") or 0)
        total_tokens = int(usage.get("total_tokens") or (input_tokens + output_tokens))
    else:
        input_tokens = int(getattr(usage, "input_tokens", 0) or 0)
        output_tokens = int(getattr(usage, "output_tokens", 0) or 0)
        total_tokens = int(
            getattr(usage, "total_tokens", 0) or (input_tokens + output_tokens)
        )

    return {
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": total_tokens,
    }


def merge_token_usage(
    base: dict[str, int] | None,
    delta: dict[str, int] | None,
) -> dict[str, int]:
    """Accumulate token usage dictionaries across graph steps."""
    first = base or empty_usage()
    second = delta or empty_usage()
    return {
        "input_tokens": first.get("input_tokens", 0) + second.get("input_tokens", 0),
        "output_tokens": first.get("output_tokens", 0) + second.get("output_tokens", 0),
        "total_tokens": first.get("total_tokens", 0) + second.get("total_tokens", 0),
    }


def _extract_chunk_fields(chunk: Any) -> tuple[Any, Any, str]:
    if isinstance(chunk, Document):
        return (
            chunk.metadata.get("chunk_id"),
            chunk.metadata.get("page_number"),
            chunk.page_content,
        )
    return (
        getattr(chunk, "id", None),
        getattr(chunk, "page_number", None),
        getattr(chunk, "content", ""),
    )


def build_context(chunks: list[Any]) -> str:
    """Build formatted PDF context from LangChain Documents or DocumentChunk rows."""
    if not chunks:
        return ""

    context_parts = []
    for chunk in chunks:
        chunk_id, page_number, content = _extract_chunk_fields(chunk)
        context_parts.append(
            f"[Chunk ID: {chunk_id} | Page {page_number}]\n\n{content}"
        )

    return "\n\n".join(context_parts)


def build_references(chunks: list[Any]) -> list[dict]:
    """Build deduplicated source references from retrieved chunks."""
    references: list[dict] = []
    seen_chunk_ids: set[Any] = set()

    for chunk in chunks:
        chunk_id, page_number, content = _extract_chunk_fields(chunk)
        if chunk_id is not None and chunk_id in seen_chunk_ids:
            continue
        if chunk_id is not None:
            seen_chunk_ids.add(chunk_id)

        references.append(
            {
                "chunk_id": chunk_id,
                "page_number": page_number,
                "source_text": content,
            }
        )

    return references


def coerce_message_text(response: Any) -> str:
    """Safely extract plain text from a LangChain message or raw response."""
    content = getattr(response, "content", response)
    if content is None:
        return ""
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and "text" in item:
                parts.append(str(item["text"]))
            elif item is not None:
                parts.append(str(item))
        return "".join(parts).strip()
    return str(content).strip()


_RAG_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", SYSTEM_INSTRUCTION),
        MessagesPlaceholder(variable_name="chat_history"),
        (
            "human",
            """====================
PDF CONTEXT
====================

{context}

====================
USER QUESTION
====================

{question}

====================
ANSWER
====================""",
        ),
    ]
)


def generate_grounded_answer(
    question: str,
    chunks: list[Any],
    chat_history: list[BaseMessage] | None = None,
    llm: BaseChatModel | None = None,
) -> dict:
    """Generate a grounded answer using a LangChain prompt and ChatGoogleGenerativeAI."""
    if not question or not question.strip():
        raise ValueError("Question cannot be empty")

    if not chunks:
        return {
            "answer": NOT_FOUND_MESSAGE,
            "usage": empty_usage(),
        }

    model = llm or get_chat_model()
    chain = _RAG_PROMPT | model
    response = chain.invoke(
        {
            "context": build_context(chunks),
            "chat_history": chat_history or [],
            "question": question,
        }
    )

    return {
        "answer": coerce_message_text(response) or NOT_FOUND_MESSAGE,
        "usage": extract_token_usage(response),
    }


def ask_llm(
    question: str,
    chunks: list[Any] | None = None,
    chat_history: list[BaseMessage] | None = None,
    llm: BaseChatModel | None = None,
) -> dict:
    """
    Generate an answer using LangChain + Gemini.

    - When chunks is None, runs a direct LLM completion (used by /api/test-llm).
    - When chunks is provided, generates an answer strictly grounded in those chunks.
    """
    if not question or not question.strip():
        raise ValueError("Question cannot be empty")

    if chunks is None:
        model = llm or get_chat_model()
        response = model.invoke([HumanMessage(content=question)])
        return {
            "answer": coerce_message_text(response),
            "usage": extract_token_usage(response),
        }

    return generate_grounded_answer(
        question=question,
        chunks=chunks,
        chat_history=chat_history,
        llm=llm,
    )
