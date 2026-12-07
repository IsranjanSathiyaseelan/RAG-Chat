import io
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pymupdf
from fastapi import HTTPException, UploadFile
from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.retrievers import BaseRetriever
from langchain_core.runnables import RunnableLambda
from pydantic import ConfigDict
from sqlalchemy.orm import Session
from starlette.datastructures import Headers

os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.api.chat import chat as chat_route
from app.api.chat import get_chat_history as get_chat_history_route
from app.api.documents import get_documents as get_documents_route
from app.api.documents import upload_document as upload_document_route
from app.main import LLMRequest, app, health, test_llm
from app.schemas.chat import ChatRequest
from app.services.chunking import (
    chunk_text,
    create_document_chunks,
    split_pdf_documents,
)
from app.services.llm import (
    NOT_FOUND_MESSAGE,
    ask_llm,
    build_references,
    coerce_message_text,
    generate_grounded_answer,
)
from app.services.pdf import extract_documents_from_pdf, extract_text_from_pdf
from app.services.rag_graph import (
    RetrievalGrade,
    build_rag_graph,
    run_rag_chat,
)
from app.services.retrieval import PgVectorDocumentRetriever


class FakeEmbeddings(Embeddings):
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [[0.1] * 768 for _ in texts]

    def embed_query(self, text: str) -> list[float]:
        return [0.1] * 768


class ScriptedRetriever(BaseRetriever):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    docs_by_call: list[list[Document]]
    queries: list[str] = []

    def _get_relevant_documents(
        self,
        query: str,
        *,
        run_manager: CallbackManagerForRetrieverRun,
    ) -> list[Document]:
        self.queries.append(query)
        idx = min(len(self.queries) - 1, len(self.docs_by_call) - 1)
        return self.docs_by_call[idx]


class ScriptedChatModel(BaseChatModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    responses: list[AIMessage]
    grades: list[RetrievalGrade] = []
    invocations: list[list[BaseMessage]] = []
    grade_calls: int = 0

    @property
    def _llm_type(self) -> str:
        return "scripted-chat"

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        self.invocations.append(messages)
        idx = min(len(self.invocations) - 1, len(self.responses) - 1)
        msg = self.responses[idx]
        return ChatResult(generations=[ChatGeneration(message=msg)])

    def with_structured_output(self, schema: Any, include_raw: bool = False, **kwargs: Any):
        def _grade(_input: Any):
            idx = min(self.grade_calls, len(self.grades) - 1)
            self.grade_calls += 1
            parsed = self.grades[idx]
            raw = AIMessage(
                content=parsed.model_dump_json(),
                usage_metadata={"input_tokens": 5, "output_tokens": 3, "total_tokens": 8},
            )
            if include_raw:
                return {"raw": raw, "parsed": parsed, "parsing_error": None}
            return parsed

        return RunnableLambda(_grade)


class TestLangChainIngestion(unittest.TestCase):
    def test_extract_and_split_pdf_preserves_page_numbers(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            pdf_path = Path(tmpdir) / "sample.pdf"
            doc = pymupdf.open()
            page1 = doc.new_page()
            page1.insert_text((72, 72), "Page one introduces LangChain and RAG architecture.")
            page2 = doc.new_page()
            page2.insert_text((72, 72), "Page two covers LangGraph stateful workflows and cycles.")
            doc.save(pdf_path)
            doc.close()

            lc_pages = extract_documents_from_pdf(str(pdf_path))
            self.assertEqual(len(lc_pages), 2)
            self.assertEqual(lc_pages[0].metadata["page_number"], 1)
            self.assertEqual(lc_pages[1].metadata["page_number"], 2)

            dict_pages = extract_text_from_pdf(str(pdf_path))
            self.assertEqual(len(dict_pages), 2)
            self.assertEqual(dict_pages[1]["page_number"], 2)

            chunks = split_pdf_documents(lc_pages, chunk_size=100, chunk_overlap=20)
            self.assertGreaterEqual(len(chunks), 2)
            self.assertEqual([c.metadata["chunk_index"] for c in chunks], list(range(len(chunks))))

            dict_chunks = create_document_chunks(dict_pages, chunk_size=100, chunk_overlap=20)
            self.assertEqual(len(dict_chunks), len(chunks))

    def test_chunk_text_validation(self):
        self.assertEqual(chunk_text("   "), [])
        with self.assertRaises(ValueError):
            chunk_text("hello", chunk_size=0)
        with self.assertRaises(ValueError):
            chunk_text("hello", chunk_size=100, chunk_overlap=-1)
        with self.assertRaises(ValueError):
            chunk_text("hello", chunk_size=100, chunk_overlap=100)


class TestLangChainRetrievalAndLLM(unittest.TestCase):
    def test_pgvector_retriever_returns_langchain_documents(self):
        fake_chunk = MagicMock()
        fake_chunk.id = 42
        fake_chunk.document_id = 7
        fake_chunk.page_number = 3
        fake_chunk.chunk_index = 1
        fake_chunk.content = "LangGraph supports cycles for corrective RAG."

        fake_db = MagicMock(spec=Session)
        fake_db.execute.return_value.all.return_value = [(fake_chunk, 0.12)]

        retriever = PgVectorDocumentRetriever(
            db=fake_db,
            document_id=7,
            top_k=5,
            embeddings=FakeEmbeddings(),
        )
        docs = retriever.invoke("What does LangGraph support?")

        self.assertEqual(len(docs), 1)
        self.assertEqual(docs[0].page_content, fake_chunk.content)
        self.assertEqual(docs[0].metadata["chunk_id"], 42)
        self.assertEqual(docs[0].metadata["page_number"], 3)
        self.assertAlmostEqual(docs[0].metadata["distance"], 0.12)

    def test_generate_grounded_answer_and_direct_ask_llm(self):
        llm = ScriptedChatModel(
            responses=[
                AIMessage(
                    content="LangGraph supports cycles.",
                    usage_metadata={
                        "input_tokens": 20,
                        "output_tokens": 6,
                        "total_tokens": 26,
                    },
                )
            ]
        )
        doc = Document(
            page_content="LangGraph supports cycles.",
            metadata={"chunk_id": 1, "page_number": 2},
        )
        result = generate_grounded_answer(
            question="What does LangGraph support?",
            chunks=[doc],
            llm=llm,
        )
        self.assertEqual(result["answer"], "LangGraph supports cycles.")
        self.assertEqual(result["usage"]["total_tokens"], 26)

        empty_result = generate_grounded_answer(
            question="Missing?",
            chunks=[],
            llm=llm,
        )
        self.assertEqual(empty_result["answer"], NOT_FOUND_MESSAGE)

        direct = ask_llm("Hello", chunks=None, llm=llm)
        self.assertEqual(direct["answer"], "LangGraph supports cycles.")

    def test_build_references_deduplicates_chunk_ids(self):
        docs = [
            Document(page_content="A", metadata={"chunk_id": 1, "page_number": 1}),
            Document(page_content="A", metadata={"chunk_id": 1, "page_number": 1}),
            Document(page_content="B", metadata={"chunk_id": 2, "page_number": 2}),
        ]
        refs = build_references(docs)
        self.assertEqual(len(refs), 2)
        self.assertEqual([r["chunk_id"] for r in refs], [1, 2])


class TestLangGraphRAGWorkflow(unittest.TestCase):
    def test_single_turn_relevant_flow(self):
        doc = Document(
            page_content="FastAPI serves the REST endpoints.",
            metadata={"chunk_id": 10, "page_number": 1},
        )
        retriever = ScriptedRetriever(docs_by_call=[[doc]], queries=[])
        llm = ScriptedChatModel(
            responses=[
                AIMessage(
                    content="FastAPI serves the REST endpoints.",
                    usage_metadata={"input_tokens": 10, "output_tokens": 7, "total_tokens": 17},
                )
            ],
            grades=[RetrievalGrade(is_relevant=True)],
        )

        graph = build_rag_graph(retriever=retriever, llm=llm)
        state = graph.invoke(
            {
                "document_id": 1,
                "question": "What serves the REST endpoints?",
                "top_k": 5,
                "chat_history": [],
                "search_query": "",
                "retrieved_docs": [],
                "is_relevant": True,
                "refined_query": None,
                "retry_count": 0,
                "answer": "",
                "references": [],
                "usage": {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
            }
        )

        self.assertEqual(state["answer"], "FastAPI serves the REST endpoints.")
        self.assertEqual(len(state["references"]), 1)
        self.assertEqual(state["usage"]["total_tokens"], 25)  # 8 (grade) + 17 (generate)
        self.assertEqual(retriever.queries, ["What serves the REST endpoints?"])

    def test_history_contextualize_and_retry_loop(self):
        irrelevant_doc = Document(
            page_content="Table of contents",
            metadata={"chunk_id": 1, "page_number": 1},
        )
        relevant_doc = Document(
            page_content="The system uses pgvector with 768 dimensions.",
            metadata={"chunk_id": 2, "page_number": 4},
        )
        retriever = ScriptedRetriever(
            docs_by_call=[[irrelevant_doc], [relevant_doc]],
            queries=[],
        )
        llm = ScriptedChatModel(
            responses=[
                # 1st call: contextualize_query
                AIMessage(
                    content="What embedding dimension does pgvector use?",
                    usage_metadata={"input_tokens": 12, "output_tokens": 8, "total_tokens": 20},
                ),
                # 2nd call: generate
                AIMessage(
                    content="It uses 768 dimensions.",
                    usage_metadata={"input_tokens": 30, "output_tokens": 5, "total_tokens": 35},
                ),
            ],
            grades=[
                RetrievalGrade(is_relevant=False, refined_query="pgvector 768 embedding dimension"),
                RetrievalGrade(is_relevant=True),
            ],
        )

        graph = build_rag_graph(retriever=retriever, llm=llm, max_retries=1)
        state = graph.invoke(
            {
                "document_id": 1,
                "question": "What dimension does it use?",
                "top_k": 5,
                "chat_history": [
                    HumanMessage(content="How are vectors stored?"),
                    AIMessage(content="Vectors are stored in pgvector."),
                ],
                "search_query": "",
                "retrieved_docs": [],
                "is_relevant": True,
                "refined_query": None,
                "retry_count": 0,
                "answer": "",
                "references": [],
                "usage": {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
            }
        )

        self.assertEqual(state["retry_count"], 1)
        self.assertEqual(
            retriever.queries,
            [
                "What embedding dimension does pgvector use?",
                "pgvector 768 embedding dimension",
            ],
        )
        self.assertEqual(state["answer"], "It uses 768 dimensions.")
        self.assertEqual(state["references"][0]["chunk_id"], 2)
        self.assertEqual(state["usage"]["total_tokens"], 20 + 8 + 8 + 35)

    def test_empty_retrieval_routes_to_fallback(self):
        retriever = ScriptedRetriever(docs_by_call=[[]], queries=[])
        llm = ScriptedChatModel(responses=[], grades=[])
        graph = build_rag_graph(retriever=retriever, llm=llm)
        state = graph.invoke(
            {
                "document_id": 1,
                "question": "Anything there?",
                "top_k": 5,
                "chat_history": [],
                "search_query": "",
                "retrieved_docs": [],
                "is_relevant": True,
                "refined_query": None,
                "retry_count": 0,
                "answer": "",
                "references": [],
                "usage": {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
            }
        )
        self.assertEqual(state["answer"], NOT_FOUND_MESSAGE)
        self.assertEqual(state["references"], [])
        self.assertEqual(len(llm.invocations), 0)

    def test_run_rag_chat_loads_history_from_db(self):
        row = MagicMock()
        row.question = "First question"
        row.answer = "First answer"

        fake_db = MagicMock()
        query_mock = fake_db.query.return_value
        query_mock.filter.return_value.order_by.return_value.limit.return_value.all.return_value = [row]

        doc = Document(
            page_content="Context text",
            metadata={"chunk_id": 5, "page_number": 1},
        )
        retriever = ScriptedRetriever(docs_by_call=[[doc]], queries=[])
        llm = ScriptedChatModel(
            responses=[
                AIMessage(content="Standalone follow up"),
                AIMessage(content="Second answer"),
            ],
            grades=[RetrievalGrade(is_relevant=True)],
        )

        result = run_rag_chat(
            db=fake_db,
            document_id=3,
            question="Follow up?",
            top_k=5,
            llm=llm,
            retriever=retriever,
        )
        self.assertEqual(result["answer"], "Second answer")
        self.assertEqual(result["search_query"], "Standalone follow up")


class TestFastAPIRoutes(unittest.TestCase):
    def test_app_registers_routes(self):
        paths = set(app.openapi()["paths"].keys())
        self.assertIn("/health", paths)
        self.assertIn("/api/chat", paths)
        self.assertIn("/api/chat/{document_id}", paths)
        self.assertIn("/api/documents/upload", paths)

    def test_health(self):
        self.assertEqual(health(), {"status": "ok"})

    def test_chat_404_when_document_missing(self):
        fake_db = MagicMock()
        fake_db.query.return_value.filter.return_value.first.return_value = None

        with self.assertRaises(HTTPException) as ctx:
            chat_route(
                ChatRequest(document_id=999, question="Hello?", top_k=5),
                db=fake_db,
            )
        self.assertEqual(ctx.exception.status_code, 404)

    def test_chat_success_persists_and_returns_references(self):
        fake_db = MagicMock()
        fake_db.query.return_value.filter.return_value.first.return_value = (1,)

        with patch(
            "app.api.chat.run_rag_chat",
            return_value={
                "answer": "Grounded answer",
                "references": [
                    {"chunk_id": 11, "page_number": 2, "source_text": "Source excerpt"}
                ],
                "usage": {"input_tokens": 10, "output_tokens": 5, "total_tokens": 15},
            },
        ):
            data = chat_route(
                ChatRequest(document_id=1, question="Explain it", top_k=5),
                db=fake_db,
            )

        self.assertEqual(data["answer"], "Grounded answer")
        self.assertEqual(data["references"][0]["chunk_id"], 11)
        self.assertEqual(data["usage"]["total_tokens"], 15)
        fake_db.add.assert_called_once()
        fake_db.commit.assert_called_once()

    def test_get_chat_history(self):
        row = MagicMock()
        row.id = 1
        row.document_id = 4
        row.question = "Q1"
        row.answer = "A1"
        row.created_at = datetime(2026, 1, 1, 12, 0, 0)

        fake_db = MagicMock()
        fake_db.query.return_value.filter.return_value.order_by.return_value.all.return_value = [row]

        history = get_chat_history_route(4, db=fake_db)
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["question"], "Q1")
        self.assertEqual(history[0]["created_at"], "2026-01-01T12:00:00+00:00")

    def test_upload_pdf_pipeline(self):
        fake_db = MagicMock()

        def assign_document_id():
            fake_db.add.call_args.args[0].id = 123

        fake_db.flush.side_effect = assign_document_id

        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((72, 72), "LangChain and LangGraph PDF upload test content.")
        pdf_bytes = doc.tobytes()
        doc.close()

        upload = UploadFile(
            file=io.BytesIO(pdf_bytes),
            filename="test.pdf",
            headers=Headers({"content-type": "application/pdf"}),
        )

        with patch(
            "app.api.documents.generate_embeddings",
            return_value=[[0.2] * 768],
        ):
            payload = upload_document_route(file=upload, db=fake_db)

        self.assertEqual(payload["filename"], "test.pdf")
        self.assertEqual(payload["document_id"], 123)
        self.assertEqual(payload["pages"], 1)
        self.assertEqual(payload["chunks"], 1)

    def test_upload_rejects_invalid_pdf_magic_bytes(self):
        fake_db = MagicMock()
        upload = UploadFile(
            file=io.BytesIO(b"not-a-pdf-content"),
            filename="fake.pdf",
            headers=Headers({"content-type": "application/pdf"}),
        )
        with self.assertRaises(HTTPException) as ctx:
            upload_document_route(file=upload, db=fake_db)
        self.assertEqual(ctx.exception.status_code, 400)

    def test_upload_accepts_octet_stream_for_valid_pdf(self):
        fake_db = MagicMock()

        def assign_document_id():
            fake_db.add.call_args.args[0].id = 55

        fake_db.flush.side_effect = assign_document_id

        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((72, 72), "Valid PDF sent as octet-stream.")
        pdf_bytes = doc.tobytes()
        doc.close()

        upload = UploadFile(
            file=io.BytesIO(pdf_bytes),
            filename="doc.pdf",
            headers=Headers({"content-type": "application/octet-stream"}),
        )
        with patch(
            "app.api.documents.generate_embeddings",
            return_value=[[0.2] * 768],
        ):
            payload = upload_document_route(file=upload, db=fake_db)
        self.assertEqual(payload["document_id"], 55)

    def test_get_documents_aggregated_counts(self):
        row = MagicMock()
        row.id = 9
        row.filename = "report.pdf"
        row.pages = 4
        row.chunks = 12

        fake_db = MagicMock()
        (
            fake_db.query.return_value.outerjoin.return_value.group_by.return_value.order_by.return_value.all.return_value
        ) = [row]

        docs = get_documents_route(db=fake_db)
        self.assertEqual(
            docs,
            [{"document_id": 9, "filename": "report.pdf", "pages": 4, "chunks": 12}],
        )

    def test_test_llm_rejects_blank_question_and_coerces_none(self):
        with self.assertRaises(HTTPException) as ctx:
            test_llm(LLMRequest(question="   "))
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertEqual(coerce_message_text(MagicMock(content=None)), "")

    def test_test_llm_returns_answer_and_usage(self):
        result = {
            "answer": "Example answer",
            "usage": {"input_tokens": 3, "output_tokens": 2, "total_tokens": 5},
        }
        with patch("app.main.ask_llm", return_value=result):
            self.assertEqual(test_llm(LLMRequest(question="Example question")), result)


if __name__ == "__main__":
    unittest.main()
