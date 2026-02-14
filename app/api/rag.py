"""
RAG API Routes — Query knowledge base and manage collections.

Endpoints:
  POST /rag/query              — RAG query (sync)
  POST /rag/query/stream       — RAG query (streaming SSE)
  GET  /rag/collections        — List collections
  POST /rag/collections        — Create collection
  DELETE /rag/collections/{name} — Delete collection
"""

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.models.document import (
    RAGQueryRequest,
    RAGQueryResponse,
    CollectionInfo,
    CollectionCreateRequest,
)
from app.services.rag_service import rag_service

router = APIRouter(prefix="/rag", tags=["RAG"])


# -----------------------------------------------------------
# RAG Query
# -----------------------------------------------------------

@router.post("/query", response_model=RAGQueryResponse)
async def rag_query(request: RAGQueryRequest):
    """
    Query the knowledge base using Retrieval-Augmented Generation.

    Flow:
    1. Embed the question
    2. Retrieve top-K relevant chunks from ChromaDB
    3. Build context prompt with retrieved sources
    4. Generate answer using selected LLM
    5. Return answer with source citations

    This mirrors Thomson Reuters CoCounsel's approach:
    retrieve from authoritative content → generate cited responses.
    """
    try:
        result = await rag_service.query(request)
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"RAG query error: {str(e)}")


@router.post("/query/stream")
async def rag_query_stream(request: RAGQueryRequest):
    """
    Stream a RAG query response via Server-Sent Events.

    Event types:
    - sources: Retrieved source documents (sent first)
    - chunk: Streaming answer text chunks
    - done: Generation complete
    """
    return StreamingResponse(
        rag_service.query_stream(request),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# -----------------------------------------------------------
# Collection Management
# -----------------------------------------------------------

@router.get("/collections", response_model=list[CollectionInfo])
async def list_collections():
    """List all knowledge base collections with document/chunk counts."""
    return await rag_service.list_collections()


@router.post("/collections", response_model=CollectionInfo)
async def create_collection(request: CollectionCreateRequest):
    """
    Create a new knowledge base collection.

    Collection names must be alphanumeric with hyphens/underscores only.
    """
    try:
        return await rag_service.create_collection(request.name)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/collections/{collection_name}")
async def delete_collection(collection_name: str):
    """
    Delete a collection and ALL its documents.

    ⚠️ This is destructive — all documents and embeddings will be removed.
    """
    deleted = await rag_service.delete_collection(collection_name)
    if not deleted:
        raise HTTPException(status_code=404, detail="Collection not found")
    return {"status": "deleted", "collection_name": collection_name}
