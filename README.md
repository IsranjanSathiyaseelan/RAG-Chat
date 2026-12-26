# RAG-Chat

![Next.js 16](https://img.shields.io/badge/Next.js%2016-000000?style=flat-square&logo=nextdotjs&logoColor=white) ![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white) ![Google Gemini](https://img.shields.io/badge/Google%20Gemini-8E75B2?style=flat-square&logo=googlegemini&logoColor=white) ![PostgreSQL + pgvector](https://img.shields.io/badge/PostgreSQL%20%2B%20pgvector-4169E1?style=flat-square&logo=postgresql&logoColor=white)

A full-stack Retrieval-Augmented Generation (RAG) app. Upload a PDF, then ask questions about it in plain language. Answers are generated with Google Gemini, using document text retrieved from PostgreSQL with pgvector. The frontend is built with Next.js.

## Table of Contents

[Overview](#overview) · [Features](#features) · [Architecture](#architecture) · [Tech Stack](#tech-stack) · [Prerequisites](#prerequisites) · [Getting Started](#getting-started) · [Environment Variables](#environment-variables) · [Project Structure](#project-structure) · [API Reference](#api-reference)

---

## Overview

RAG-Chat lets you chat with the contents of your PDF files. Instead of relying on general knowledge, the app answers from the text of the document you uploaded, and every answer includes the source page and chunk references.

## Features

- **PDF upload:** Upload PDFs up to 10 MB by drag-and-drop or file picker.
- **Semantic search:** Document text is split into chunks, embedded with Google Gemini, and stored in pgvector for fast similarity search.
- **Grounded answers:** Responses are generated only from the retrieved document content, with page and chunk references.
- **Persistent chat history:** Conversations are saved per document in PostgreSQL and restored when you reload.
- **Multiple documents:** Upload several documents and switch between them.
- **Responsive UI:** The layout adapts to mobile screens, with a drawer for navigation.
- **Graceful error handling:** If the backend is unavailable, the app shows a clear message instead of a raw error.

## Architecture

```mermaid
flowchart TD
    browser["<b>Browser (Next.js)</b><br/>Upload PDF → Chat UI → Document sidebar"]

    subgraph backend["FastAPI backend"]
        upload["<b>POST /api/documents/upload</b><br/>PyMuPDF → chunk text → Gemini embeddings → pgvector"]
        chat["<b>POST /api/chat</b><br/>embed question → pgvector similarity search<br/>→ Gemini generates answer → save to database"]
        other["GET /api/documents<br/>GET /api/chat/{document_id}<br/>DELETE /api/documents/{id}"]
    end

    db[("PostgreSQL + pgvector<br/>Tables: documents, chunks, chat_history")]

    browser -- "HTTP (Axios)" --> backend
    backend -- "SQLAlchemy + psycopg" --> db
```

## Tech Stack

### Frontend

| Technology | Purpose |
| --- | --- |
| [![Next.js 16](https://img.shields.io/badge/Next.js%2016-000000?style=flat-square&logo=nextdotjs&logoColor=white)](https://nextjs.org) | React framework (App Router) |
| [![React 19](https://img.shields.io/badge/React%2019-20232A?style=flat-square&logo=react&logoColor=61DAFB)](https://react.dev) | UI library |
| [![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?style=flat-square&logo=typescript&logoColor=white)](https://www.typescriptlang.org) | Static typing |
| [![Tailwind CSS v4](https://img.shields.io/badge/Tailwind%20CSS%20v4-06B6D4?style=flat-square&logo=tailwindcss&logoColor=white)](https://tailwindcss.com) | Styling |
| [![Axios](https://img.shields.io/badge/Axios-5A29E4?style=flat-square&logo=axios&logoColor=white)](https://axios-http.com) | HTTP client with interceptors |
| [![Lucide React](https://img.shields.io/badge/Lucide%20React-F56565?style=flat-square&logo=lucide&logoColor=white)](https://lucide.dev) | Icons |

### Backend

| Technology | Purpose |
| --- | --- |
| [![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com) | Async REST API framework |
| [![Google Gemini (google-genai)](https://img.shields.io/badge/Google%20Gemini%20(google--genai)-8E75B2?style=flat-square&logo=googlegemini&logoColor=white)](https://ai.google.dev) | Text embeddings and answer generation |
| [![PostgreSQL + pgvector](https://img.shields.io/badge/PostgreSQL%20%2B%20pgvector-4169E1?style=flat-square&logo=postgresql&logoColor=white)](https://github.com/pgvector/pgvector) | Vector similarity search |
| [![SQLAlchemy 2](https://img.shields.io/badge/SQLAlchemy%202-D71F00?style=flat-square&logo=sqlalchemy&logoColor=white)](https://www.sqlalchemy.org) | ORM and database access |
| [![Alembic](https://img.shields.io/badge/Alembic-6BA81E?style=flat-square)](https://alembic.sqlalchemy.org) | Database migrations |
| [![PyMuPDF](https://img.shields.io/badge/PyMuPDF-B31B1B?style=flat-square)](https://pymupdf.readthedocs.io) | PDF parsing and text extraction |
| [![Uvicorn](https://img.shields.io/badge/Uvicorn-2094F3?style=flat-square)](https://www.uvicorn.org) | ASGI server |
| [![Python 3.14+](https://img.shields.io/badge/Python%203.14%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org) | Runtime |

---

## Prerequisites

Install the following before you start:

- Node.js 24 and npm
- Python 3.14 or newer, and `uv` (recommended) or `pip`
- PostgreSQL with pgvector installed
- A Google AI API key with access to the Gemini embedding and generation models

## Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/your-username/RAG-Chat.git
cd RAG-Chat
```

### 2. Set up the backend

Go to the backend folder:

```bash
cd server
```

Install dependencies with `uv`:

```bash
uv sync
```

Or with `pip`:

```bash
pip install -r requirements.txt
```

Create your environment file, then edit `.env` using the [Environment Variables](#environment-variables) section below:

```bash
cp .env.example .env
```

Create the database referenced by `DATABASE_URL`, then start the development server. The API initializes its tables on startup.

> [!NOTE]
> If the application role cannot create extensions, enable `vector` in that database as an administrator first.

```bash
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

With the pip installation, run the same command without `uv run`.

The API runs at `http://127.0.0.1:8000`, and interactive docs are at `http://127.0.0.1:8000/docs`.

### 3. Set up the frontend

Open a second terminal and go to the frontend folder:

```bash
cd client
```

Install dependencies:

```bash
npm ci
```

Create `client/.env.local` if your API runs at a different URL than the default shown below.

Start the development server:

```bash
npm run dev
```

The app runs at `http://localhost:3000`.

---

## Environment Variables

### Backend (`server/.env`)

| Variable | Description | Example |
| --- | --- | --- |
| `DATABASE_URL` | PostgreSQL connection string | See `server/.env.example` |
| `GEMINI_API_KEY` | Google AI API key | Set in `server/.env` |
| `UPLOAD_DIR` | Folder where uploaded PDFs are stored | `./uploads` |

### Frontend (`client/.env.local`)

| Variable | Description | Default |
| --- | --- | --- |
| `NEXT_PUBLIC_API_URL` | Base URL of the backend | `http://127.0.0.1:8000` |

### Containers

For Docker Compose, copy the root `.env.example` to `.env`, fill in the three values, and run `docker compose up --build`. Use the same PostgreSQL password in `POSTGRES_PASSWORD` and `DATABASE_URL`, with URL encoding in the connection string. PostgreSQL uses `POSTGRES_PASSWORD` when initializing a new volume. For an existing database, rotate the PostgreSQL role password and update the connection string to match.

For Kubernetes, supply a Secret named `ragchat-secrets` in the deployment namespace with `POSTGRES_PASSWORD`, `DATABASE_URL`, and `GEMINI_API_KEY`. Use `postgres` as the database hostname in the connection string.

---

## Project Structure

```text
RAG-Chat/
├── client/                      # Next.js frontend
│   ├── app/
│   │   ├── page.tsx             # Main page
│   │   ├── layout.tsx           # Root layout
│   │   └── globals.css          # Global styles
│   ├── components/
│   │   ├── Chat.tsx             # Chat interface and message history
│   │   ├── PdfUpload.tsx        # Drag-and-drop PDF uploader
│   │   ├── DocumentSidebar.tsx  # Desktop document list
│   │   ├── MobileDrawer.tsx     # Mobile navigation drawer
│   │   ├── DocumentList.tsx     # Shared document list component
│   │   ├── Message.tsx          # Single chat message
│   │   ├── Sources.tsx          # Source reference display
│   │   ├── Header.tsx           # Top navigation bar
│   │   ├── Toast.tsx            # Toast notifications
│   │   └── Loading.tsx          # Full-page loading state
│   ├── lib/
│   │   └── api.ts               # Axios client and API functions
│   └── types/                   # Shared TypeScript types
│
└── server/                      # FastAPI backend
    ├── app/
    │   ├── main.py              # App entry point
    │   ├── api/                 # Route handlers (documents, chat)
    │   ├── services/            # Business logic (RAG pipeline)
    │   ├── models/              # SQLAlchemy ORM models
    │   ├── schemas/             # Pydantic request/response schemas
    │   └── db/                  # Database session and connection
    └── alembic/                 # Migration scripts
```

## API Reference

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/documents` | List all uploaded documents |
| `POST` | `/api/documents/upload` | Upload and process a PDF |
| `DELETE` | `/api/documents/{id}` | Delete a document and its data |
| `GET` | `/api/chat/{document_id}` | Get the chat history for a document |
| `POST` | `/api/chat` | Ask a question about a document |

Full interactive docs are available at `http://127.0.0.1:8000/docs` while the backend is running.
