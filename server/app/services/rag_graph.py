from typing import Any, Literal, TypedDict

from langchain_core.documents import Document
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.retrievers import BaseRetriever
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.constants import (
    CONTEXTUALIZE_SYSTEM_PROMPT,
    DEFAULT_GRAPH_MAX_RETRIES,
    DEFAULT_HISTORY_LIMIT,
    DEFAULT_TOP_K,
    GRADE_SYSTEM_PROMPT,
    NOT_FOUND_MESSAGE,
)
from app.enums import RagGraphNode
from app.models.chat import ChatMessage
from app.services.llm import (
    build_context,
    build_references,
    coerce_message_text,
    empty_usage,
    extract_token_usage,
    generate_grounded_answer,
    get_chat_model,
    merge_token_usage,
)
from app.services.retrieval import PgVectorDocumentRetriever


class RetrievalGrade(BaseModel):
    """Structured relevance assessment for retrieved PDF chunks."""

    is_relevant: bool = Field(
        description=(
            "True if the retrieved PDF chunks contain information useful for "
            "answering or addressing the user's question; False otherwise."
        )
    )
    refined_query: str | None = Field(
        default=None,
        description=(
            "If is_relevant is False, a better alternative search query with "
            "keywords or synonyms to re-query the PDF; otherwise null."
        ),
    )


class RAGState(TypedDict):
    """State passed between LangGraph nodes during PDF question answering."""

    document_id: int
    question: str
    top_k: int
    chat_history: list[BaseMessage]
    search_query: str
    retrieved_docs: list[Document]
    is_relevant: bool
    refined_query: str | None
    retry_count: int
    answer: str
    references: list[dict]
    usage: dict[str, int]


_CONTEXTUALIZE_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", CONTEXTUALIZE_SYSTEM_PROMPT),
        MessagesPlaceholder(variable_name="chat_history"),
        ("human", "{question}"),
    ]
)

_GRADE_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", GRADE_SYSTEM_PROMPT),
        (
            "human",
            "Question: {question}\n\nRetrieved excerpts:\n{context}",
        ),
    ]
)


def load_langchain_history(
    db: Session,
    document_id: int,
    limit: int = DEFAULT_HISTORY_LIMIT,
) -> list[BaseMessage]:
    """Load recent document chat turns from PostgreSQL as LangChain messages."""
    rows = (
        db.query(ChatMessage)
        .filter(ChatMessage.document_id == document_id)
        .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
        .limit(limit)
        .all()
    )

    messages: list[BaseMessage] = []
    for row in reversed(rows):
        messages.append(HumanMessage(content=row.question))
        messages.append(AIMessage(content=row.answer))
    return messages


def build_rag_graph(
    retriever: BaseRetriever,
    llm: BaseChatModel,
    max_retries: int = DEFAULT_GRAPH_MAX_RETRIES,
):
    """Build and compile the stateful LangGraph RAG workflow."""

    def contextualize_query(state: RAGState) -> dict[str, Any]:
        history = state.get("chat_history") or []
        question = state["question"].strip()

        if not history:
            return {
                "search_query": question,
                "usage": state.get("usage") or empty_usage(),
            }

        try:
            chain = _CONTEXTUALIZE_PROMPT | llm
            response = chain.invoke(
                {
                    "chat_history": history,
                    "question": question,
                }
            )
            rewritten = coerce_message_text(response) or question
            usage = merge_token_usage(
                state.get("usage"),
                extract_token_usage(response),
            )
            return {
                "search_query": rewritten,
                "usage": usage,
            }
        except Exception:
            return {
                "search_query": question,
                "usage": state.get("usage") or empty_usage(),
            }

    def retrieve(state: RAGState) -> dict[str, Any]:
        query = state.get("search_query") or state["question"]
        docs = retriever.invoke(query)
        return {"retrieved_docs": docs}

    def grade_documents(state: RAGState) -> dict[str, Any]:
        docs = state.get("retrieved_docs") or []
        if not docs:
            return {
                "is_relevant": False,
                "refined_query": None,
            }

        if not hasattr(llm, "with_structured_output"):
            return {
                "is_relevant": True,
                "refined_query": None,
            }

        try:
            structured_llm = llm.with_structured_output(
                RetrievalGrade,
                include_raw=True,
            )
            chain = _GRADE_PROMPT | structured_llm
            grading_query = state.get("search_query") or state["question"]
            result = chain.invoke(
                {
                    "question": grading_query,
                    "context": build_context(docs),
                }
            )

            parsed = result.get("parsed") if isinstance(result, dict) else result
            raw_msg = result.get("raw") if isinstance(result, dict) else None
            usage = merge_token_usage(
                state.get("usage"),
                extract_token_usage(raw_msg) if raw_msg is not None else empty_usage(),
            )

            if isinstance(parsed, RetrievalGrade):
                return {
                    "is_relevant": parsed.is_relevant,
                    "refined_query": parsed.refined_query,
                    "usage": usage,
                }
            return {
                "is_relevant": True,
                "refined_query": None,
                "usage": usage,
            }
        except Exception:
            pass

        return {
            "is_relevant": True,
            "refined_query": None,
        }

    def route_after_grading(
        state: RAGState,
    ) -> Literal[
        RagGraphNode.GENERATE,
        RagGraphNode.REWRITE_FOR_RETRY,
        RagGraphNode.FALLBACK,
    ]:
        docs = state.get("retrieved_docs") or []
        if not docs:
            return RagGraphNode.FALLBACK

        if state.get("is_relevant", True):
            return RagGraphNode.GENERATE

        if state.get("retry_count", 0) < max_retries:
            return RagGraphNode.REWRITE_FOR_RETRY

        return RagGraphNode.FALLBACK

    def rewrite_for_retry(state: RAGState) -> dict[str, Any]:
        current_query = state.get("search_query") or state["question"]
        refined = (state.get("refined_query") or "").strip()
        next_query = (
            refined
            if refined and refined.lower() != current_query.lower()
            else f"{state['question']} key details summary"
        )
        return {
            "search_query": next_query,
            "retry_count": state.get("retry_count", 0) + 1,
        }

    def generate(state: RAGState) -> dict[str, Any]:
        docs = state.get("retrieved_docs") or []
        result = generate_grounded_answer(
            question=state["question"],
            chunks=docs,
            chat_history=state.get("chat_history") or [],
            llm=llm,
        )
        usage = merge_token_usage(state.get("usage"), result["usage"])
        references = (
            []
            if result["answer"].strip() == NOT_FOUND_MESSAGE
            else build_references(docs)
        )
        return {
            "answer": result["answer"],
            "references": references,
            "usage": usage,
        }

    def fallback(state: RAGState) -> dict[str, Any]:
        return {
            "answer": NOT_FOUND_MESSAGE,
            "references": [],
            "usage": state.get("usage") or empty_usage(),
        }

    workflow = StateGraph(RAGState)
    workflow.add_node(RagGraphNode.CONTEXTUALIZE_QUERY, contextualize_query)
    workflow.add_node(RagGraphNode.RETRIEVE, retrieve)
    workflow.add_node(RagGraphNode.GRADE_DOCUMENTS, grade_documents)
    workflow.add_node(RagGraphNode.REWRITE_FOR_RETRY, rewrite_for_retry)
    workflow.add_node(RagGraphNode.GENERATE, generate)
    workflow.add_node(RagGraphNode.FALLBACK, fallback)

    workflow.add_edge(START, RagGraphNode.CONTEXTUALIZE_QUERY)
    workflow.add_edge(RagGraphNode.CONTEXTUALIZE_QUERY, RagGraphNode.RETRIEVE)
    workflow.add_edge(RagGraphNode.RETRIEVE, RagGraphNode.GRADE_DOCUMENTS)
    workflow.add_conditional_edges(
        RagGraphNode.GRADE_DOCUMENTS,
        route_after_grading,
        {
            RagGraphNode.GENERATE: RagGraphNode.GENERATE,
            RagGraphNode.REWRITE_FOR_RETRY: RagGraphNode.REWRITE_FOR_RETRY,
            RagGraphNode.FALLBACK: RagGraphNode.FALLBACK,
        },
    )
    workflow.add_edge(RagGraphNode.REWRITE_FOR_RETRY, RagGraphNode.RETRIEVE)
    workflow.add_edge(RagGraphNode.GENERATE, END)
    workflow.add_edge(RagGraphNode.FALLBACK, END)

    return workflow.compile()


def run_rag_chat(
    db: Session,
    document_id: int,
    question: str,
    top_k: int = DEFAULT_TOP_K,
    llm: BaseChatModel | None = None,
    retriever: BaseRetriever | None = None,
    chat_history: list[BaseMessage] | None = None,
) -> dict[str, Any]:
    """Execute the LangGraph RAG pipeline for a document question."""
    if not question or not question.strip():
        raise ValueError("Question cannot be empty")

    if top_k <= 0:
        raise ValueError("top_k must be greater than 0")

    active_history = (
        chat_history
        if chat_history is not None
        else load_langchain_history(db=db, document_id=document_id)
    )
    active_retriever = retriever or PgVectorDocumentRetriever(
        db=db,
        document_id=document_id,
        top_k=top_k,
    )
    active_llm = llm or get_chat_model()

    graph = build_rag_graph(
        retriever=active_retriever,
        llm=active_llm,
    )

    final_state = graph.invoke(
        {
            "document_id": document_id,
            "question": question,
            "top_k": top_k,
            "chat_history": active_history,
            "search_query": question,
            "retrieved_docs": [],
            "is_relevant": True,
            "refined_query": None,
            "retry_count": 0,
            "answer": "",
            "references": [],
            "usage": empty_usage(),
        }
    )

    return {
        "answer": final_state["answer"],
        "references": final_state["references"],
        "usage": final_state["usage"],
        "search_query": final_state.get("search_query", question),
        "retry_count": final_state.get("retry_count", 0),
    }
