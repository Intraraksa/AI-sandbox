"""
Data models for Documents and RAG operations.
"""

from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, Field
import uuid


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


# ============================================================
# Document Models
# ============================================================

class DocumentMetadata(BaseModel):
    """Metadata extracted from a document."""
    page_count: int = 1
    word_count: int = 0
    language: str = "en"
    extra: dict = {}


class DocumentRecord(BaseModel):
    """A document stored in the system."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str = "default"
    filename: str
    file_type: str
    file_size_bytes: int = 0
    collection_name: str
    chunk_count: int = 0
    status: str = "uploading"  # uploading | processing | indexed | error
    error_message: Optional[str] = None
    metadata: DocumentMetadata = DocumentMetadata()
    created_at: datetime = Field(default_factory=utc_now)


class DocumentSummary(BaseModel):
    """Summary for listing documents."""
    id: str
    filename: str
    file_type: str
    file_size_bytes: int
    collection_name: str
    chunk_count: int
    status: str
    created_at: datetime


class ChunkInfo(BaseModel):
    """Information about a document chunk."""
    chunk_id: str
    chunk_index: int
    content: str
    word_count: int
    metadata: dict = {}


# ============================================================
# Collection Models
# ============================================================

class CollectionInfo(BaseModel):
    """Information about a ChromaDB collection."""
    name: str
    document_count: int = 0
    chunk_count: int = 0


class CollectionCreateRequest(BaseModel):
    """Request to create a new collection."""
    name: str = Field(..., min_length=1, max_length=100, pattern=r"^[a-zA-Z0-9_-]+$")
    description: str = ""


# ============================================================
# RAG Query Models
# ============================================================

class RAGQueryRequest(BaseModel):
    """Request for a RAG query."""
    question: str
    collection_name: str
    model_id: str = "gpt-4o"
    top_k: int = Field(default=5, ge=1, le=20)
    temperature: float = Field(default=0.3, ge=0.0, le=2.0)
    max_tokens: int = Field(default=2048, ge=100, le=8192)
    score_threshold: float = Field(default=0.0, ge=0.0, le=1.0)
    stream: bool = False


class RAGSourceResponse(BaseModel):
    """A source document in a RAG response."""
    document_name: str
    chunk_index: int
    content: str
    relevance_score: float


class RAGQueryResponse(BaseModel):
    """Response from a RAG query."""
    answer: str
    sources: list[RAGSourceResponse]
    model_id: str
    query: str
    collection_name: str
    metrics: dict = {}


# ============================================================
# Upload Models
# ============================================================

class UploadSettings(BaseModel):
    """Settings for document upload processing."""
    collection_name: str = "default"
    chunk_size: int = Field(default=1000, ge=100, le=5000)
    chunk_overlap: int = Field(default=200, ge=0, le=1000)
    chunking_strategy: str = "recursive"  # recursive | sentence
