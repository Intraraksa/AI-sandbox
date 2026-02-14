"""
Open Arena — Main FastAPI Application

TR Labs-inspired AI Playground with:
- Multi-model chat (OpenAI, Gemini)
- RAG pipeline (Phase 2)
- Chain builder (Phase 3)
- Analytics dashboard

Run: uvicorn app.main:app --reload
Docs: http://localhost:8000/docs
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.db.mongodb import mongodb
from app.db.redis import redis_manager
from app.middleware.usage_tracker import UsageTrackerMiddleware
from app.middleware.rate_limiter import RateLimiterMiddleware

# API Routers
from app.api.chat import router as chat_router
from app.api.analytics import router as analytics_router
from app.api.rag import router as rag_router
from app.api.documents import router as documents_router
from app.api.chains import router as chains_router
from app.api.auth import router as auth_router


# ============================================================
# Application Lifecycle
# ============================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup & shutdown events."""
    # --- Startup ---
    print("🚀 Starting Open Arena...")
    await mongodb.connect()

    try:
        await redis_manager.connect()
    except Exception as e:
        print(f"⚠️  Redis not available (optional): {e}")

    try:
        from app.db.chromadb import chroma_manager
        chroma_manager.connect()
    except Exception as e:
        print(f"⚠️  ChromaDB not available (RAG disabled): {e}")

    print(f"🔑 Active LLM providers: {settings.available_providers or ['none — set API keys in .env']}")
    print(f"📄 API docs: http://{settings.api_host}:{settings.api_port}/docs")
    print("✅ Open Arena ready!")

    yield

    # --- Shutdown ---
    print("🛑 Shutting down Open Arena...")
    await mongodb.disconnect()
    await redis_manager.disconnect()
    try:
        from app.db.chromadb import chroma_manager
        chroma_manager.disconnect()
    except Exception:
        pass


# ============================================================
# FastAPI App
# ============================================================

app = FastAPI(
    title="Open Arena",
    description=(
        "TR Labs-inspired AI Playground — "
        "Multi-model chat, RAG pipeline, chain builder, and analytics."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)


# ============================================================
# Middleware (order matters — outermost first)
# ============================================================

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rate limiting
app.add_middleware(RateLimiterMiddleware)

# Usage tracking
app.add_middleware(UsageTrackerMiddleware)


# ============================================================
# API Routes
# ============================================================

app.include_router(auth_router, prefix="/api/v1")
app.include_router(chat_router, prefix="/api/v1")
app.include_router(analytics_router, prefix="/api/v1")
app.include_router(rag_router, prefix="/api/v1")
app.include_router(documents_router, prefix="/api/v1")
app.include_router(chains_router, prefix="/api/v1")


# ============================================================
# Health & Info Endpoints
# ============================================================

@app.get("/", tags=["Health"])
async def root():
    """Root endpoint — API info."""
    return {
        "name": "Open Arena",
        "version": "1.0.0",
        "description": "TR Labs-inspired AI Playground",
        "docs": "/docs",
        "status": "running",
    }


@app.get("/health", tags=["Health"])
async def health_check():
    """Health check endpoint."""
    health = {
        "status": "healthy",
        "services": {},
    }

    # Check MongoDB
    try:
        await mongodb.client.admin.command("ping")
        health["services"]["mongodb"] = "connected"
    except Exception:
        health["services"]["mongodb"] = "disconnected"
        health["status"] = "degraded"

    # Check Redis
    try:
        if redis_manager.client:
            await redis_manager.client.ping()
            health["services"]["redis"] = "connected"
        else:
            health["services"]["redis"] = "not configured"
    except Exception:
        health["services"]["redis"] = "disconnected"

    # Check LLM providers
    health["services"]["llm_providers"] = settings.available_providers or ["none"]

    # Check ChromaDB
    try:
        from app.db.chromadb import chroma_manager
        if chroma_manager.client:
            chroma_manager.client.heartbeat()
            health["services"]["chromadb"] = "connected"
        else:
            health["services"]["chromadb"] = "not configured"
    except Exception:
        health["services"]["chromadb"] = "disconnected"

    return health
