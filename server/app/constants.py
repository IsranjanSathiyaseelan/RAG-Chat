# API metadata & CORS
API_TITLE = "PDF RAG Chat API"
API_DESCRIPTION = (
    "LangChain + LangGraph RAG API for asking questions about uploaded PDF documents"
)
API_VERSION = "1.0.0"
DEFAULT_CORS_ORIGINS = "http://localhost:3000,http://127.0.0.1:3000"

# Upload & PDF processing
DEFAULT_UPLOAD_DIR = "uploads"
PDF_CONTENT_TYPE = "application/pdf"
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
UPLOAD_READ_CHUNK_SIZE = 1024 * 1024  # 1 MB

# Text splitting
DEFAULT_CHUNK_SIZE = 1000
DEFAULT_CHUNK_OVERLAP = 200
CHUNK_SEPARATORS = ["\n\n", "\n", ". ", " ", ""]

# Embeddings & retrieval
DEFAULT_EMBEDDING_MODEL = "gemini-embedding-001"
EMBEDDING_DIMENSION = 768
DEFAULT_TOP_K = 5
MIN_TOP_K = 1
MAX_TOP_K = 20

# LLM & LangGraph workflow
DEFAULT_MODEL_NAME = "gemini-3.1-flash-lite"
DEFAULT_LLM_TEMPERATURE = 0.0
DEFAULT_LLM_MAX_RETRIES = 3
DEFAULT_HISTORY_LIMIT = 10
DEFAULT_GRAPH_MAX_RETRIES = 1

NOT_FOUND_MESSAGE = "I couldn't find that information in the uploaded document."

SYSTEM_INSTRUCTION = """You are a PDF question-answering assistant.

Answer the user's question ONLY using the provided PDF context.

Rules:
- Do not use outside knowledge.
- Do not guess.
- Do not invent information.
- Do not assume information that is not present in the context.
- The provided PDF context is the only source of truth.
- If the answer cannot be found in the provided PDF context, respond exactly:

I couldn't find that information in the uploaded document.

Give a clear and concise answer."""

CONTEXTUALIZE_SYSTEM_PROMPT = (
    "Given a chat history and the latest user question which might reference "
    "context in the chat history, formulate a standalone search query that can "
    "be understood without the chat history. Do NOT answer the question; just "
    "return the standalone search query as plain text."
)

GRADE_SYSTEM_PROMPT = (
    "You are a grader assessing whether retrieved PDF excerpts are relevant "
    "to a user's question. Mark is_relevant=True if ANY excerpt relates to "
    "or partially answers the question (including broad summary requests). "
    "Mark is_relevant=False only if the excerpts are completely unrelated, "
    "and suggest a refined_query with alternative keywords."
)
