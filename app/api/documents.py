"""
Documents API Routes — Upload, manage, and inspect documents.

Endpoints:
  POST   /documents/upload           — Upload & process a document
  GET    /documents                   — List all documents
  GET    /documents/{id}              — Get document details
  DELETE /documents/{id}              — Delete document & embeddings
  GET    /documents/{id}/chunks       — View document chunks
  GET    /documents/supported-types   — List supported file types
"""

from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from typing import Optional

from app.models.document import DocumentSummary, ChunkInfo, UploadSettings
from app.services.rag_service import rag_service
from app.core.doc_processor import SUPPORTED_EXTENSIONS

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    collection_name: str = Form(default="default"),
    chunk_size: int = Form(default=1000),
    chunk_overlap: int = Form(default=200),
    chunking_strategy: str = Form(default="recursive"),
):
    """
    Upload a document, parse it, chunk it, embed it, and store in ChromaDB.

    Supports: PDF, DOCX, TXT, MD, CSV, JSON

    The document goes through:
    1. File validation & saving
    2. Text extraction (PDF/DOCX/TXT parsing)
    3. Text cleaning & normalization
    4. Chunking (recursive or sentence-based)
    5. Embedding generation
    6. Storage in ChromaDB vector store
    7. Metadata saved to MongoDB

    Form params:
    - file: The document file
    - collection_name: Target collection (default: "default")
    - chunk_size: Characters per chunk (default: 1000)
    - chunk_overlap: Overlap between chunks (default: 200)
    - chunking_strategy: "recursive" or "sentence" (default: "recursive")
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required")

    settings = UploadSettings(
        collection_name=collection_name,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        chunking_strategy=chunking_strategy,
    )

    try:
        content = await file.read()
        doc = await rag_service.upload_document(
            file_content=content,
            filename=file.filename,
            upload_settings=settings,
        )
        return {
            "status": "success",
            "document": {
                "id": doc.id,
                "filename": doc.filename,
                "file_type": doc.file_type,
                "chunk_count": doc.chunk_count,
                "collection_name": doc.collection_name,
                "status": doc.status,
            },
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


@router.get("", response_model=list[DocumentSummary])
async def list_documents(collection_name: Optional[str] = None):
    """List all uploaded documents, optionally filtered by collection."""
    return await rag_service.list_documents(collection_name=collection_name)


@router.get("/supported-types")
async def supported_types():
    """List supported file types for upload."""
    return {
        "supported_extensions": SUPPORTED_EXTENSIONS,
        "description": {
            ".pdf": "PDF documents",
            ".docx": "Microsoft Word documents",
            ".doc": "Microsoft Word documents (legacy)",
            ".txt": "Plain text files",
            ".md": "Markdown files",
            ".csv": "Comma-separated values",
            ".json": "JSON files",
        },
    }


@router.get("/{document_id}")
async def get_document(document_id: str):
    """Get detailed information about a document."""
    doc = await rag_service.get_document(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


@router.delete("/{document_id}")
async def delete_document(document_id: str):
    """Delete a document and its chunks from the vector store."""
    deleted = await rag_service.delete_document(document_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Document not found")
    return {"status": "deleted", "document_id": document_id}


@router.get("/{document_id}/chunks", response_model=list[ChunkInfo])
async def get_document_chunks(document_id: str):
    """View all chunks for a document (useful for debugging/inspection)."""
    chunks = await rag_service.get_document_chunks(document_id)
    if not chunks:
        raise HTTPException(
            status_code=404,
            detail="No chunks found. Document may not be indexed yet.",
        )
    return chunks
