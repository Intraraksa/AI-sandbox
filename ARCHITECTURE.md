# 🏗️ Open Arena — Backend Architecture Document

## Project Overview

**Open Arena** is a TR Labs-inspired enterprise AI playground that enables users to experiment with multiple LLM providers, build RAG pipelines, design visual workflows, and monitor usage analytics — all through a unified platform.

---

## Tech Stack Summary

| Layer | Technology | Version | Purpose |
|-------|-----------|---------|---------|
| **API Framework** | FastAPI | 0.115+ | Async REST API, WebSocket, auto-docs |
| **LLM Orchestration** | LangChain + LangGraph | 0.3+ | Multi-model routing, chain execution, agents |
| **Vector Database** | ChromaDB | 0.5+ | Document embeddings, similarity search |
| **Database** | MongoDB | 7.0+ | Users, chat history, analytics, chain configs |
| **Embeddings** | OpenAI `text-embedding-3-small` / SentenceTransformers | — | Document & query embedding |
| **Document Processing** | Unstructured + PyPDF2 | — | PDF, DOCX, TXT parsing & chunking |
| **Authentication** | JWT + OAuth2 (FastAPI) | — | Stateless auth |
| **Task Queue** | Celery + Redis | — | Async document processing, chain execution |
| **Cache** | Redis | 7.0+ | Response caching, rate limiting, sessions |
| **Containerization** | Docker + docker-compose | — | One-command local setup |
| **LLM Providers** | OpenAI, Google Gemini | — | GPT-4o, Gemini Pro (extensible to Claude, Llama) |

---

## Project Structure

```
open-arena/
├── docker-compose.yml          # MongoDB, Redis, ChromaDB, API
├── .env.example                # Environment variables template
├── requirements.txt            # Python dependencies
├── Makefile                    # Common commands
│
├── app/
│   ├── main.py                 # FastAPI app entry point
│   ├── config.py               # Settings & environment config
│   │
│   ├── api/                    # API Routes
│   │   ├── __init__.py
│   │   ├── chat.py             # Multi-model chat endpoints
│   │   ├── rag.py              # RAG pipeline endpoints
│   │   ├── chains.py           # Chain builder endpoints
│   │   ├── analytics.py        # Analytics & metrics endpoints
│   │   ├── documents.py        # Document upload & management
│   │   └── auth.py             # Authentication endpoints
│   │
│   ├── core/                   # Core Business Logic
│   │   ├── __init__.py
│   │   ├── llm_router.py       # Multi-model LLM routing & streaming
│   │   ├── rag_pipeline.py     # RAG: embed → retrieve → generate
│   │   ├── chain_engine.py     # Chain builder execution engine
│   │   ├── doc_processor.py    # Document parsing & chunking
│   │   └── embeddings.py       # Embedding provider abstraction
│   │
│   ├── models/                 # Data Models (Pydantic + MongoDB)
│   │   ├── __init__.py
│   │   ├── chat.py             # ChatMessage, Conversation
│   │   ├── document.py         # Document, Chunk
│   │   ├── chain.py            # ChainConfig, Node, Connection
│   │   ├── analytics.py        # UsageEvent, Metrics
│   │   └── user.py             # User, Session
│   │
│   ├── db/                     # Database Layer
│   │   ├── __init__.py
│   │   ├── mongodb.py          # MongoDB connection & operations
│   │   ├── chromadb.py         # ChromaDB vector store operations
│   │   └── redis.py            # Redis cache & queue
│   │
│   ├── services/               # Service Layer
│   │   ├── __init__.py
│   │   ├── chat_service.py     # Chat orchestration logic
│   │   ├── rag_service.py      # RAG orchestration logic
│   │   ├── chain_service.py    # Chain execution logic
│   │   └── analytics_service.py # Analytics aggregation
│   │
│   └── middleware/             # Middleware
│       ├── __init__.py
│       ├── auth.py             # JWT verification
│       ├── rate_limiter.py     # Rate limiting with Redis
│       └── usage_tracker.py    # Auto-log all API usage
│
├── frontend/                   # React frontend (separate)
│   └── ...
│
└── tests/
    ├── test_chat.py
    ├── test_rag.py
    ├── test_chains.py
    └── test_analytics.py
```

---

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                        React Frontend                           │
│   Multi-Model Chat │ RAG Playground │ Chain Builder │ Analytics  │
└──────────────┬──────────────────────────────────────────────────┘
               │ REST API + WebSocket (streaming)
               ▼
┌─────────────────────────────────────────────────────────────────┐
│                     FastAPI Backend                              │
│                                                                 │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────────┐   │
│  │ Chat API │  │ RAG API  │  │Chain API │  │Analytics API │   │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └──────┬───────┘   │
│       │              │             │                │            │
│  ┌────▼──────────────▼─────────────▼────────────────▼───────┐  │
│  │                   Service Layer                           │  │
│  │  chat_service │ rag_service │ chain_service │ analytics   │  │
│  └────┬──────────────┬─────────────┬────────────────┬───────┘  │
│       │              │             │                │            │
│  ┌────▼──────────────▼─────────────▼────────────────┘           │
│  │              Core Engine                                     │
│  │  ┌─────────────┐  ┌──────────────┐  ┌─────────────────┐    │
│  │  │ LLM Router  │  │ RAG Pipeline │  │ Chain Engine     │    │
│  │  │ (LangChain) │  │ (LangChain)  │  │ (LangGraph)     │    │
│  │  └──────┬──────┘  └──────┬───────┘  └────────┬────────┘    │
│  └─────────┼────────────────┼────────────────────┘              │
└────────────┼────────────────┼───────────────────────────────────┘
             │                │
     ┌───────▼───────┐  ┌────▼──────┐  ┌───────────┐  ┌────────┐
     │  LLM APIs     │  │ ChromaDB  │  │  MongoDB   │  │ Redis  │
     │ OpenAI/Gemini │  │ (Vectors) │  │ (Data)     │  │(Cache) │
     └───────────────┘  └───────────┘  └───────────┘  └────────┘
```

---

## API Endpoints Design

### 1. Chat API (`/api/v1/chat`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/chat/completions` | Send prompt to selected models |
| POST | `/chat/completions/stream` | SSE streaming responses |
| GET | `/chat/conversations` | List user conversations |
| GET | `/chat/conversations/{id}` | Get conversation history |
| DELETE | `/chat/conversations/{id}` | Delete conversation |
| GET | `/chat/models` | List available models + status |

### 2. RAG API (`/api/v1/rag`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/rag/query` | Query documents with RAG |
| POST | `/rag/query/stream` | Streaming RAG response |
| GET | `/rag/collections` | List knowledge base collections |
| POST | `/rag/collections` | Create new collection |
| DELETE | `/rag/collections/{id}` | Delete collection |

### 3. Documents API (`/api/v1/documents`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/documents/upload` | Upload & process document |
| GET | `/documents` | List all documents |
| GET | `/documents/{id}` | Get document details + chunks |
| DELETE | `/documents/{id}` | Delete document & embeddings |
| GET | `/documents/{id}/chunks` | View document chunks |

### 4. Chains API (`/api/v1/chains`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/chains` | Save chain configuration |
| GET | `/chains` | List saved chains |
| GET | `/chains/{id}` | Get chain config |
| PUT | `/chains/{id}` | Update chain config |
| DELETE | `/chains/{id}` | Delete chain |
| POST | `/chains/{id}/run` | Execute chain |
| GET | `/chains/{id}/runs` | Get execution history |

### 5. Analytics API (`/api/v1/analytics`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/analytics/overview` | Dashboard summary stats |
| GET | `/analytics/usage` | Usage over time |
| GET | `/analytics/models` | Model usage breakdown |
| GET | `/analytics/costs` | Token/cost tracking |
| GET | `/analytics/top-chains` | Most used chains |

---

## MongoDB Collections Schema

### `conversations`
```json
{
  "_id": "ObjectId",
  "user_id": "string",
  "title": "string",
  "models": ["gpt-4o", "claude-sonnet"],
  "messages": [
    {
      "id": "uuid",
      "role": "user | assistant",
      "content": "string",
      "model_id": "string | null",
      "metadata": {
        "latency_ms": 1234,
        "tokens_used": 487,
        "cost_usd": 0.0023
      },
      "created_at": "datetime"
    }
  ],
  "created_at": "datetime",
  "updated_at": "datetime"
}
```

### `documents`
```json
{
  "_id": "ObjectId",
  "user_id": "string",
  "filename": "string",
  "file_type": "pdf | docx | txt",
  "file_size_bytes": 2400000,
  "collection_id": "string",
  "chunk_count": 47,
  "status": "uploading | processing | indexed | error",
  "metadata": {
    "page_count": 12,
    "word_count": 5400,
    "language": "en"
  },
  "created_at": "datetime"
}
```

### `chains`
```json
{
  "_id": "ObjectId",
  "user_id": "string",
  "name": "string",
  "description": "string",
  "nodes": [
    {
      "id": "string",
      "type": "prompt | llm | retriever | transform | output | condition",
      "position": { "x": 100, "y": 200 },
      "config": {}
    }
  ],
  "connections": [
    { "from_node": "string", "to_node": "string" }
  ],
  "created_at": "datetime",
  "updated_at": "datetime"
}
```

### `usage_events`
```json
{
  "_id": "ObjectId",
  "user_id": "string",
  "event_type": "chat | rag_query | chain_run | doc_upload",
  "model_id": "string | null",
  "tokens_input": 150,
  "tokens_output": 300,
  "latency_ms": 1834,
  "cost_usd": 0.0045,
  "metadata": {},
  "created_at": "datetime"
}
```

---

## Key Design Decisions

### 1. LLM Router Pattern
ใช้ **Factory + Strategy pattern** ผ่าน LangChain — model-agnostic interface ที่ switch provider ได้โดยไม่ต้องเปลี่ยน business logic

### 2. RAG Pipeline Architecture
```
Upload → Parse (Unstructured) → Chunk (recursive splitter)
  → Embed (OpenAI/local) → Store (ChromaDB)

Query → Embed query → Retrieve top-K → Rerank (optional)
  → Inject context → LLM Generate → Return + sources
```

### 3. Chain Engine (LangGraph-based)
แต่ละ node ใน chain map กับ LangGraph node — รองรับ sequential, parallel, conditional branching

### 4. Streaming Architecture
ใช้ **Server-Sent Events (SSE)** ผ่าน FastAPI `StreamingResponse` สำหรับ real-time LLM output

### 5. Usage Tracking
ทุก API call ถูก log อัตโนมัติผ่าน middleware → MongoDB `usage_events` → aggregate สำหรับ dashboard

---

## Environment Variables

```env
# API
API_HOST=0.0.0.0
API_PORT=8000
SECRET_KEY=your-secret-key
JWT_ALGORITHM=HS256

# MongoDB
MONGODB_URL=mongodb://localhost:27017
MONGODB_DB=open_arena

# Redis
REDIS_URL=redis://localhost:6379

# ChromaDB
CHROMA_HOST=localhost
CHROMA_PORT=8001

# LLM Providers
OPENAI_API_KEY=sk-...
GOOGLE_API_KEY=AI...

# Embeddings
EMBEDDING_PROVIDER=openai  # or "local"
EMBEDDING_MODEL=text-embedding-3-small
```

---

## Development Phases

### Phase 1 — Foundation (สร้างก่อน)
- [x] Project structure + Docker setup
- [ ] FastAPI app + config + MongoDB connection
- [ ] LLM Router (OpenAI + Gemini)
- [ ] Basic chat API with streaming
- [ ] Usage tracking middleware

### Phase 2 — RAG Pipeline
- [ ] Document upload + processing
- [ ] ChromaDB integration
- [ ] RAG query endpoint with sources
- [ ] Collection management

### Phase 3 — Chain Builder
- [ ] Chain CRUD API
- [ ] LangGraph execution engine
- [ ] Node types implementation
- [ ] Run history tracking

### Phase 4 — Analytics + Polish
- [ ] Analytics aggregation queries
- [ ] Dashboard API endpoints
- [ ] Rate limiting
- [ ] Authentication
- [ ] Frontend integration

---

## Docker Services

```yaml
services:
  api:        # FastAPI backend (port 8000)
  mongodb:    # MongoDB 7.0 (port 27017)
  redis:      # Redis 7 (port 6379)
  chromadb:   # ChromaDB (port 8001)
  frontend:   # React dev server (port 3000) — optional
```
