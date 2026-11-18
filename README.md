# MAXX: Memory-Centric Cognitive AI System

MAXX is a local-first, memory-centric cognitive backend designed to provide persistent, long-term memory and retrieval intelligence for large language models. Rather than relying on static prompt stuffing or third-party cloud memory platforms, MAXX implements a layered cognitive architecture with automated memory extraction, duplicate reinforcement, intent-aware retrieval, multi-factor ranking, diversity selection (MMR), and higher-order reflection synthesis.

---

## Architecture Overview

MAXX operates on a **Memory-First, Local-First** philosophy: robust memory representation and retrieval intelligence precede autonomous agent behavior. All language inference and vector embeddings run strictly on local infrastructure.

```
                    ┌────────────────────────────────────────────────────────┐
                    │                      User Message                      │
                    └───────────────────────────┬────────────────────────────┘
                                                │
                 ┌──────────────────────────────┴──────────────────────────────┐
                 ▼                                                             ▼
     [Conversation Persistence]                                     [Memory Extraction]
     Store message in PostgreSQL                                    Ollama (qwen2.5-coder:14b)
                 │                                                  Extract: content, type, salience
                 │                                                             │
                 │                                                  [Salience Filter >= 0.70]
                 │                                                             │
                 │                                                  [Importance Scoring]
                 │                                                  Base × Type Multiplier
                 │                                                             │
                 │                                                  [Embedding Generation]
                 │                                                  Ollama (mxbai-embed-large: 1024d)
                 │                                                             │
                 │                                                  [Vector Deduplication]
                 │                                                  Cosine Distance < 0.20?
                 │                                                  ├─ Yes: Reinforce (+1.0 importance)
                 │                                                  └─ No:  Insert new Memory row
                 │                                                             │
                 ▼                                                             ▼
     [Intent Detection] ◄─────────────────────────────────────────── [Reflection Trigger]
     Classify query intent                                          Fires every 10 new memories;
     (goals, preferences, self_summary,                             synthesizes higher-order
      project, general)                                             abstractions with evidence links
                 │
                 ▼
     [Retrieval & Candidate Selection]
     Strict Similarity Gating (ADR-019) -> exclude candidates below intent threshold
     5-Component Retrieval Ranking (ADR-017) -> compute composite score
     Reflection Retrieval -> retrieve relevant synthesized reflections
                 │
                 ▼
     [Global MMR Diversity Pass] (ADR-023)
     Penalize redundant candidates (lambda = 0.60, bounded by intent limit)
                 │
                 ▼
     [Context Assembly & LLM Response]
     Inject retrieved context into system prompt -> generate response via Ollama
                 │
                 ▼
     [Assistant Response Persistence]
     Persist assistant turn to messages table
```

---

## Core Capabilities

- **Automated Memory Extraction**: Messages are parsed into structured memory candidates (`content`, `memory_type`, `salience`). Only high-salience memories ($\ge 0.70$) are retained.
- **Type-Aware Importance Scoring**: Salience is scaled by domain type multipliers (goal: 1.15, preference: 1.10, project: 1.08, fact: 1.05, general: 1.0) and capped at 5.0.
- **Vector Deduplication & Reinforcement**: Memories are embedded into 1024-dimensional vectors. When a new memory has cosine distance $< 0.20$ to an existing record, the system reinforces the existing memory's importance rather than polluting storage with duplicate rows.
- **Strict Similarity Gating (ADR-019)**: Relevance is verified *before* ranking. Ranking signals cannot bypass failed semantic relevance thresholds, preventing context contamination.
- **5-Component Retrieval Ranking (ADR-017)**: Memories meeting the similarity threshold are ranked using a composite formula:
  $$\text{Score} = 0.55 \times \text{Sim} + 0.15 \times \text{Sal} + 0.15 \times \text{Imp} + 0.10 \times \text{Freq} + 0.05 \times \text{Rec}$$
  - $\text{Imp} = 1 - e^{-\text{importance} / 5.0}$ (exponential saturation)
  - $\text{Freq} = 1 - e^{-\text{retrieval\_count} / 3.0}$ (frequency normalization)
  - $\text{Rec} = e^{-\lambda \times \text{hours}}$ ($\lambda = \ln(2)/24$, 24-hour half-life decay)
- **Maximal Marginal Relevance (MMR) Diversity**: Context selection applies MMR ($\lambda = 0.60$) over combined memories and reflections to maximize information novelty and avoid redundant context.
- **Higher-Order Reflection**: Tracks memories accumulating after the latest reflection. When $\ge 10$ new memories exist, an event-driven cycle synthesizes cross-memory reflections with verifiable evidence links.
- **Privacy-Safe Logging**: Server logs emit only structured operational metadata. Raw user prompts and sensitive memory texts are never leaked to standard logs.

---

## Technology Stack

| Layer | Component | Specification |
|---|---|---|
| **Framework** | FastAPI / Starlette | Async Python REST API with lifespan lifecycle management |
| **Database** | PostgreSQL + pgvector | Relational storage with 1024-dimensional vector indexing (`Vector(1024)`) |
| **ORM** | SQLAlchemy 2.0 (Async) | `asyncpg` driver with async session management |
| **LLM Inference** | Ollama (Local) | `qwen2.5-coder:14b` for chat orchestration and reflection synthesis |
| **Embeddings** | Ollama (Local) | `mxbai-embed-large` generating 1024-dimensional dense vectors |
| **Validation** | Pydantic v2 | Strict request validation and settings parsing |
| **Testing** | pytest & pytest-asyncio | Pure unit test suite with mock DB fixtures and safety guards |

---

## Setup & Installation

### 1. Prerequisites

- Python 3.11+
- PostgreSQL with `pgvector` installed:
  ```sql
  CREATE DATABASE maxx_db;
  \c maxx_db
  CREATE EXTENSION IF NOT EXISTS vector;
  ```
- Ollama running locally with the required models:
  ```bash
  ollama pull qwen2.5-coder:14b
  ollama pull mxbai-embed-large
  ```

### 2. Environment Configuration

Clone the repository and prepare the configuration:

```bash
cd backend
cp .env.example .env
```

Configure `backend/.env` with your local database credentials:

```ini
APP_NAME=MAXX
DEBUG=false
LOG_LEVEL=INFO
DATABASE_URL=postgresql+asyncpg://postgres:your_password@localhost:5432/maxx_db
DB_ECHO=false
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_CHAT_MODEL=qwen2.5-coder:14b
OLLAMA_EMBED_MODEL=mxbai-embed-large
```

> **Security Note:** Never commit `.env` or credentials to version control. The repository's `.gitignore` excludes all `.env` files while allowing `.env.example`.

### 3. Install Dependencies

Create and activate a virtual environment, then install requirements:

```bash
python -m venv .venv

# Windows PowerShell:
.\.venv\Scripts\Activate.ps1

# Linux / macOS:
source .venv/bin/activate

pip install -r requirements.txt
```

---

## Running the Application

Start the FastAPI application from the `backend/` directory:

```bash
cd backend
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Database tables and missing columns are automatically initialized on startup through the FastAPI lifespan handler.

---

## Verified API Reference

All routes are registered directly in `app/main.py`:

| Method | Endpoint | Description | Request / Parameters |
|---|---|---|---|
| `GET` | `/` | Root status message | None |
| `GET` | `/health` | Health check endpoint | None |
| `GET` | `/db-test` | PostgreSQL connectivity probe | None |
| `POST` | `/chat` | Orchestrated chat turn (extraction, retrieval, context injection, LLM reply) | JSON: `{"message": str, "conversation_id": int \| null}` |
| `POST` | `/conversation` | Create a new conversation session | None |
| `POST` | `/conversation/{id}/message` | Append a message to an existing conversation | Query params: `role: str`, `content: str` |
| `GET` | `/conversation/{id}/messages` | Get message history for a conversation | Path param: `id: int` |
| `POST` | `/memory/store` | Manually store memory with vector deduplication | Query params: `content: str`, `memory_type: str`, `conversation_id: int \| null` |
| `GET` | `/memory/search` | Search memories using semantic similarity | Query params: `query: str`, `limit: int` (default: 20) |

---

## Running Safe Tests

MAXX includes a dedicated, non-destructive unit test suite covering scoring formulas, strict similarity gating, MMR selection, embedding parsers, privacy logging, and safety guards:

```bash
cd backend
pytest -v
```

### Destructive Test Safety Guard

Integration scripts that execute `DELETE` or `TRUNCATE` operations (`validate_importance.py`, `check_duplicate_reflection.py`, `test_context_integration.py`) are protected by a **fail-closed guard** (`app.core.test_safety.assert_disposable_database`). 

These scripts refuse to execute against development or production databases (`maxx_db`). To run them safely against an isolated disposable database:

```bash
# Windows PowerShell example:
$env:MAXX_TEST_DATABASE_URL="postgresql+asyncpg://postgres:pass@localhost:5432/maxx_disposable_test"
$env:ALLOW_DESTRUCTIVE_TESTS="1"
python validate_importance.py
```

---

## Known Limitations & Design Boundary

- **Local Machine Requirements**: Running `qwen2.5-coder:14b` locally requires adequate GPU VRAM (or system RAM for CPU offloading).
- **Single-User Architecture**: MAXX is designed as a personal cognitive assistant backend. Multi-tenancy and user authentication are reserved for future phases.
- **Synchronous Reflection in Chat Loop**: Reflections are evaluated during chat orchestration; while non-blocking on failure, heavy reflection cycles can introduce turn latency if many memories accumulate simultaneously.
