# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Open Arena is an LLM comparison platform where users can chat with multiple AI models side-by-side (arena mode), use RAG with uploaded documents, build multi-step LLM chains, and view usage analytics. It has a Python FastAPI backend and a React+Vite frontend, orchestrated via Docker Compose.

## Development Commands

All development runs through Docker Compose via the Makefile:

```bash
make setup          # First-time: copies .env.example → .env
make up             # Start all services (API :8000, Frontend :3000, MongoDB, Redis, ChromaDB)
make down           # Stop all services
make build          # Rebuild containers (no cache)
make test           # Run pytest: docker-compose exec api pytest tests/ -v
make logs           # Tail API logs
make logs-frontend  # Tail frontend logs
make shell          # Shell into API container
make health         # Quick API health check (curl /health)
make mongo          # MongoDB shell (mongosh open_arena)
make redis-cli      # Redis CLI
```

Frontend dev server (Vite on port 3000) proxies `/api` requests to the backend on port 8000.

## Architecture

**Request flow:** Browser → Vite dev proxy → FastAPI (CORS → RateLimiter → UsageTracker → Router) → Service → Core Engine → DB

**Backend (`app/`)** — Python FastAPI, async throughout:
- `api/` — Route handlers grouped by feature: auth, chat, rag, documents, chains, analytics. All under `/api/v1/`.
- `services/` — Orchestration layer between routes and core engines.
- `core/` — Business logic: `llm_router.py` (LangChain-based multi-model concurrent execution via `asyncio.gather`), `rag_pipeline.py` (embed→retrieve→generate with citations), `chain_engine.py` (LangGraph-inspired node execution), `doc_processor.py` (PDF/DOCX/TXT chunking), `embeddings.py` (OpenAI or local SentenceTransformers).
- `models/` — Pydantic v2 request/response schemas.
- `db/` — Async DB managers: `mongodb.py` (Motor), `chromadb.py` (HTTP client, cosine similarity), `redis.py`.
- `middleware/` — `auth.py` (JWT via python-jose, HS256), `rate_limiter.py` (Redis sliding window), `usage_tracker.py` (logs to MongoDB).
- `config.py` — Pydantic Settings, reads from `.env`.

**Frontend (`frontend/src/`)** — React 18, no TypeScript, no router, no state management library:
- `SandBox.jsx` — Single large component containing all views (Chat, RAG, Chain Builder, Analytics).
- `api.js` — `ApiClient` singleton: raw `fetch`, JWT in `localStorage` (`arena_token` key), SSE streaming via `ReadableStream`.
- `hooks.js` — Custom React hooks.

**Databases:**
- MongoDB (port 27017): users, conversations, documents, chains, chain_runs, usage_events, api_logs. Indexes auto-created on startup.
- ChromaDB (port 8001→8000): vector embeddings for RAG document chunks.
- Redis (port 6379): rate limiting counters, optional (app degrades gracefully without it).

## Key Patterns

- **Auth**: JWT Bearer tokens. Protected routes use `Depends(get_current_user)`, optional auth uses `Depends(get_optional_user)`.
- **Streaming**: SSE via `StreamingResponse`. Events formatted as `data: {"model_id": "...", "chunk": "...", "done": false}\n\n`.
- **Multi-model chat**: `LLMRouter` dispatches to multiple models concurrently. Individual model errors are returned as error strings, not exceptions.
- **LLM providers**: OpenAI (gpt-4o, gpt-4o-mini) and Google (gemini-2.0-flash, gemini-2.0-flash-lite) via LangChain. API keys configured in `.env`.
- **Embeddings**: Configurable via `EMBEDDING_PROVIDER` env var — `"openai"` (requires API key) or `"local"` (SentenceTransformers, free).

## Environment

Copy `.env.example` to `.env` and add at least one LLM provider API key (OPENAI_API_KEY or GOOGLE_API_KEY). See `.env.example` for all configuration options.
