import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import text

from app.api import chat, documents
from app.constants import (
    API_DESCRIPTION,
    API_TITLE,
    API_VERSION,
    DEFAULT_CORS_ORIGINS,
)
from app.db.database import Base, engine
from app.models import (
    Document,
    DocumentChunk,
    ChatMessage,
)  # noqa: F401 — registers tables with Base.metadata
from app.services.llm import ask_llm

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    with engine.begin() as connection:
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        Base.metadata.create_all(bind=connection)
    yield


# --------------------------------------------------
# FastAPI Application
# --------------------------------------------------

app = FastAPI(
    title=API_TITLE,
    description=API_DESCRIPTION,
    version=API_VERSION,
    lifespan=lifespan,
)


# --------------------------------------------------
# CORS
# --------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip()
        for origin in os.getenv("CORS_ORIGINS", DEFAULT_CORS_ORIGINS).split(",")
        if origin.strip()
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------
# API Routers
# --------------------------------------------------

app.include_router(documents.router)
app.include_router(chat.router)


# --------------------------------------------------
# Request Schemas
# --------------------------------------------------

class LLMRequest(BaseModel):
    question: str


# --------------------------------------------------
# Routes
# --------------------------------------------------

@app.get("/")
def root():
    return {
        "message": "PDF RAG Chat API is running"
    }


@app.get("/health")
def health():
    return {
        "status": "ok"
    }


@app.post("/api/test-llm")
def test_llm(request: LLMRequest):
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    try:
        return ask_llm(request.question)
    except Exception as exc:
        logger.error("LLM test failed (%s)", type(exc).__name__)
        raise HTTPException(
            status_code=502,
            detail="Unable to generate an answer at this time.",
        ) from None
