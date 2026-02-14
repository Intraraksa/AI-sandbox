# 🏟️ Open Arena

**TR Labs-inspired AI Playground** — A full-stack platform for multi-model chat, RAG pipelines, visual workflow chains, and usage analytics.

Built by **Nate Intraraksa** as a portfolio demonstration of enterprise AI platform architecture.

---

## 🚀 Quick Start

```bash
# 1. Clone & configure
git clone <repo-url> && cd open-arena
cp .env.example .env
# Edit .env → add your OPENAI_API_KEY and/or GOOGLE_API_KEY

# 2. Start everything
make up

# 3. Open in browser
# Frontend:  http://localhost:3000
# API Docs:  http://localhost:8000/docs
# Health:    http://localhost:8000/health
```

### Prerequisites
- Docker & Docker Compose
- At least one LLM API key (OpenAI or Google Gemini)

---

## 🏗️ Architecture

```
┌──────────────┐     ┌──────────────────────────────────────┐
│  React App   │────▶│  FastAPI Backend (Port 8000)          │
│  (Port 3000) │◀────│                                      │
└──────────────┘     │  ┌─────────┐ ┌──────┐ ┌──────────┐  │
                     │  │Chat API │ │RAG   │ │Chains API│  │
                     │  │         │ │API   │ │          │  │
                     │  └────┬────┘ └──┬───┘ └────┬─────┘  │
                     │       │         │          │         │
                     │  ┌────▼─────────▼──────────▼─────┐  │
                     │  │    Service Layer               │  │
                     │  │  ChatService │ RAGService      │  │
                     │  │  ChainService│ AnalyticsService│  │
                     │  └────┬─────────┬──────────┬─────┘  │
                     │       │         │          │         │
                     │  ┌────▼────┐┌───▼───┐┌────▼─────┐  │
                     │  │LLM     ││RAG    ││Chain     │  │
                     │  │Router  ││Pipeline││Engine    │  │
                     │  └────┬───┘└───┬───┘└────┬─────┘  │
                     └───────┼────────┼─────────┼────────┘
                             │        │         │
               ┌─────────────┼────────┼─────────┼─────────────┐
               │   ┌─────────▼┐ ┌─────▼──┐ ┌───▼──────────┐  │
               │   │OpenAI    │ │ChromaDB│ │MongoDB       │  │
               │   │Gemini    │ │Vectors │ │Data + Users  │  │
               │   └──────────┘ └────────┘ └──────────────┘  │
               │                            ┌──────────────┐  │
               │                            │Redis Cache   │  │
               │                            └──────────────┘  │
               └───────────────────────────────────────────────┘
```

### Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React + Vite |
| Backend | FastAPI + Pydantic v2 + Motor (async MongoDB) |
| LLM Orchestration | LangChain + LangGraph patterns |
| Vector DB | ChromaDB |
| Database | MongoDB 7.0 |
| Cache | Redis 7 |
| Auth | JWT (python-jose + bcrypt) |
| Deployment | Docker Compose (5 services) |

---

## 📡 API Reference

### Authentication
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/auth/register` | Create account |
| POST | `/api/v1/auth/login` | Login → JWT token |
| GET | `/api/v1/auth/me` | Current user profile |
| POST | `/api/v1/auth/refresh` | Refresh JWT token |

### Multi-Model Chat
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/chat/completions` | Send to multiple models (parallel) |
| POST | `/api/v1/chat/completions/stream` | Stream from single model (SSE) |
| GET | `/api/v1/chat/models` | List available models |
| GET | `/api/v1/chat/conversations` | List conversations |

### RAG Pipeline
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/documents/upload` | Upload & auto-index document |
| POST | `/api/v1/rag/query` | Query with source citations |
| POST | `/api/v1/rag/query/stream` | Streaming RAG (SSE) |
| GET | `/api/v1/rag/collections` | List knowledge bases |

### Chain Builder
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/chains` | Create workflow chain |
| GET | `/api/v1/chains/templates` | Pre-built templates |
| POST | `/api/v1/chains/{id}/run` | Execute chain |
| POST | `/api/v1/chains/{id}/run/stream` | Stream execution (SSE) |
| GET | `/api/v1/chains/{id}/runs` | Execution history |

### Analytics
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/analytics/overview` | Dashboard summary |
| GET | `/api/v1/analytics/models` | Model usage breakdown |
| GET | `/api/v1/analytics/timeline` | Usage over time |

Full interactive docs at **http://localhost:8000/docs**

---

## 🔗 Chain Builder Node Types

| Node | Description | Config |
|------|-------------|--------|
| **Prompt** | Format template with `{variables}` | `template`, `input_variables` |
| **LLM** | Call OpenAI/Gemini | `model_id`, `temperature`, `system_prompt` |
| **Retriever** | RAG search from ChromaDB | `collection_name`, `top_k` |
| **Transform** | Data operations (regex, truncate, etc.) | `operation`, `params` |
| **Output** | Format final result | `format` (text/json/markdown) |
| **Condition** | If/else branching | `condition_type`, `value` |

### Pre-built Templates
1. **Simple Q&A** — Prompt → LLM → Output
2. **RAG Pipeline** — Retrieve + Augment → Generate with citations
3. **Summarize & Translate** — Multi-step, multi-model chain
4. **Conditional Router** — Branch by content type

---

## 🔧 Development

```bash
make up              # Start all services
make down            # Stop all services
make logs            # View API logs
make logs-frontend   # View frontend logs
make shell           # Shell into API container
make mongo           # MongoDB shell
make redis-cli       # Redis CLI
make health          # Quick health check
make build           # Rebuild containers
make clean           # Remove all data (destructive!)
```

---

## 📊 Project Stats

| Component | Files | Lines |
|-----------|-------|-------|
| API Routes | 6 | ~750 |
| Core Engines | 5 | ~1,650 |
| Services | 4 | ~1,200 |
| Models | 5 | ~640 |
| DB/Middleware/Auth | 7 | ~520 |
| Frontend (React) | 5 | ~1,650 |
| Config/Infra | 8 | ~350 |
| **Total** | **~40 files** | **~6,700+ lines** |

---

## 🎯 Inspired By

**Thomson Reuters Open Arena** — An enterprise AI platform enabling 19,000+ employees to experiment with LLMs, build workflows, and drive AI adoption across legal, tax, and compliance domains.

This project demonstrates the same architectural patterns:
- Multi-model LLM routing (model-agnostic design)
- RAG over domain-specific documents with citations
- Visual workflow builder (LangGraph execution model)
- Usage analytics and governance tracking
- JWT authentication for multi-user support

---

## 📜 License

MIT — Built for portfolio demonstration purposes.
