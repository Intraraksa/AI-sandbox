"""
RAG Service — Orchestrates document management and RAG queries.

Handles the full lifecycle:
- Document upload & processing
- Embedding & storage in ChromaDB
- RAG query execution
- Collection management
- Usage event logging
"""

import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import AsyncGenerator

from bson import ObjectId

from app.config import settings
from app.db.mongodb import mongodb
from app.db.chromadb import chroma_manager
from app.core.doc_processor import doc_processor, SUPPORTED_EXTENSIONS
from app.core.embeddings import embedding_provider
from app.core.rag_pipeline import rag_pipeline
from app.models.document import (
    DocumentRecord,
    DocumentSummary,
    DocumentMetadata,
    ChunkInfo,
    CollectionInfo,
    RAGQueryRequest,
    RAGQueryResponse,
    RAGSourceResponse,
    UploadSettings,
)
from app.models.analytics import UsageEvent


UPLOAD_DIR = os.environ.get("UPLOAD_DIR", "/app/uploads")


class RAGService:
    """Service layer for RAG operations."""

    def __init__(self):
        # Ensure upload directory exists
        os.makedirs(UPLOAD_DIR, exist_ok=True)

    # -----------------------------------------------------------
    # Document Upload & Processing
    # -----------------------------------------------------------

    async def upload_document(
        self,
        file_content: bytes,
        filename: str,
        upload_settings: UploadSettings | None = None,
        user_id: str = "default",
    ) -> DocumentRecord:
        """
        Upload, parse, chunk, embed, and store a document.

        Flow:
        1. Save file to disk
        2. Create document record (status: processing)
        3. Parse document text
        4. Chunk text
        5. Embed chunks
        6. Store in ChromaDB
        7. Update document record (status: indexed)
        """
        if upload_settings is None:
            upload_settings = UploadSettings()

        # Validate file type
        ext = Path(filename).suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            raise ValueError(
                f"Unsupported file type: {ext}. "
                f"Supported: {', '.join(SUPPORTED_EXTENSIONS)}"
            )

        # 1. Save file
        file_path = os.path.join(UPLOAD_DIR, f"{user_id}_{filename}")
        with open(file_path, "wb") as f:
            f.write(file_content)

        # 2. Create document record
        doc_record = DocumentRecord(
            user_id=user_id,
            filename=filename,
            file_type=ext.lstrip("."),
            file_size_bytes=len(file_content),
            collection_name=upload_settings.collection_name,
            status="processing",
        )

        # Save to MongoDB
        doc_dict = doc_record.model_dump()
        result = await mongodb.documents.insert_one(doc_dict)
        doc_id = str(result.inserted_id)

        try:
            # 3. Parse document
            parsed_doc, chunks = doc_processor.process(
                file_path=file_path,
                chunk_size=upload_settings.chunk_size,
                chunk_overlap=upload_settings.chunk_overlap,
                strategy=upload_settings.chunking_strategy,
            )

            if not chunks:
                raise ValueError("Document produced no chunks after processing")

            # 4. Embed chunks
            chunk_texts = [c.content for c in chunks]
            embeddings = await embedding_provider.embed_documents(chunk_texts)

            # 5. Store in ChromaDB
            chunk_ids = [c.id for c in chunks]
            chunk_metadatas = []
            for c in chunks:
                meta = {
                    "source": filename,
                    "file_type": parsed_doc.file_type,
                    "chunk_index": c.chunk_index,
                    "document_id": doc_id,
                    "user_id": user_id,
                }
                chunk_metadatas.append(meta)

            chroma_manager.add_documents(
                collection_name=upload_settings.collection_name,
                ids=chunk_ids,
                documents=chunk_texts,
                metadatas=chunk_metadatas,
                embeddings=embeddings,
            )

            # 6. Update record as indexed
            await mongodb.documents.update_one(
                {"_id": result.inserted_id},
                {
                    "$set": {
                        "status": "indexed",
                        "chunk_count": len(chunks),
                        "metadata": DocumentMetadata(
                            page_count=parsed_doc.page_count,
                            word_count=parsed_doc.word_count,
                        ).model_dump(),
                    }
                },
            )

            doc_record.status = "indexed"
            doc_record.chunk_count = len(chunks)
            doc_record.id = doc_id

            # Log usage event
            await self._log_usage(user_id, "doc_upload", metadata={
                "filename": filename,
                "chunks": len(chunks),
                "collection": upload_settings.collection_name,
            })

        except Exception as e:
            # Mark as error
            await mongodb.documents.update_one(
                {"_id": result.inserted_id},
                {"$set": {"status": "error", "error_message": str(e)}},
            )
            doc_record.status = "error"
            doc_record.error_message = str(e)
            raise

        finally:
            # Clean up temp file
            if os.path.exists(file_path):
                os.remove(file_path)

        return doc_record

    # -----------------------------------------------------------
    # Document CRUD
    # -----------------------------------------------------------

    async def list_documents(
        self, user_id: str = "default", collection_name: str | None = None
    ) -> list[DocumentSummary]:
        """List all documents, optionally filtered by collection."""
        query = {"user_id": user_id}
        if collection_name:
            query["collection_name"] = collection_name

        cursor = mongodb.documents.find(query).sort("created_at", -1)

        documents = []
        async for doc in cursor:
            documents.append(
                DocumentSummary(
                    id=str(doc["_id"]),
                    filename=doc["filename"],
                    file_type=doc["file_type"],
                    file_size_bytes=doc.get("file_size_bytes", 0),
                    collection_name=doc["collection_name"],
                    chunk_count=doc.get("chunk_count", 0),
                    status=doc.get("status", "unknown"),
                    created_at=doc.get("created_at", datetime.now(timezone.utc)),
                )
            )
        return documents

    async def get_document(self, document_id: str) -> dict | None:
        """Get document details."""
        doc = await mongodb.documents.find_one({"_id": ObjectId(document_id)})
        if doc:
            doc["id"] = str(doc.pop("_id"))
        return doc

    async def delete_document(self, document_id: str) -> bool:
        """
        Delete a document and its chunks from ChromaDB.
        """
        doc = await mongodb.documents.find_one({"_id": ObjectId(document_id)})
        if not doc:
            return False

        # Delete chunks from ChromaDB
        collection_name = doc.get("collection_name", "default")
        try:
            collection = chroma_manager.get_collection(collection_name)
            if collection:
                # Find and delete chunks for this document
                results = collection.get(
                    where={"document_id": document_id},
                )
                if results and results["ids"]:
                    collection.delete(ids=results["ids"])
        except Exception:
            pass  # ChromaDB cleanup is best-effort

        # Delete from MongoDB
        result = await mongodb.documents.delete_one({"_id": ObjectId(document_id)})
        return result.deleted_count > 0

    async def get_document_chunks(self, document_id: str) -> list[ChunkInfo]:
        """Get all chunks for a document."""
        doc = await mongodb.documents.find_one({"_id": ObjectId(document_id)})
        if not doc:
            return []

        collection_name = doc.get("collection_name", "default")

        try:
            collection = chroma_manager.get_collection(collection_name)
            if not collection:
                return []

            results = collection.get(
                where={"document_id": document_id},
            )

            if not results or not results["ids"]:
                return []

            chunks = []
            for i, (chunk_id, content, meta) in enumerate(
                zip(results["ids"], results["documents"], results["metadatas"])
            ):
                chunks.append(
                    ChunkInfo(
                        chunk_id=chunk_id,
                        chunk_index=meta.get("chunk_index", i),
                        content=content,
                        word_count=len(content.split()),
                        metadata=meta,
                    )
                )

            chunks.sort(key=lambda c: c.chunk_index)
            return chunks

        except Exception:
            return []

    # -----------------------------------------------------------
    # Collection Management
    # -----------------------------------------------------------

    async def list_collections(self, user_id: str = "default") -> list[CollectionInfo]:
        """List all collections with document counts."""
        # Get ChromaDB collections
        chroma_collections = chroma_manager.list_collections()

        # Enrich with document counts from MongoDB
        collections = []
        for col in chroma_collections:
            doc_count = await mongodb.documents.count_documents({
                "user_id": user_id,
                "collection_name": col["name"],
                "status": "indexed",
            })
            collections.append(
                CollectionInfo(
                    name=col["name"],
                    document_count=doc_count,
                    chunk_count=col["count"],
                )
            )

        return collections

    async def create_collection(self, name: str) -> CollectionInfo:
        """Create a new ChromaDB collection."""
        chroma_manager.get_or_create_collection(name)
        return CollectionInfo(name=name, document_count=0, chunk_count=0)

    async def delete_collection(self, name: str) -> bool:
        """Delete a collection and all its documents."""
        # Delete all document records for this collection
        await mongodb.documents.delete_many({"collection_name": name})

        # Delete ChromaDB collection
        return chroma_manager.delete_collection(name)

    # -----------------------------------------------------------
    # RAG Query
    # -----------------------------------------------------------

    async def query(
        self, request: RAGQueryRequest, user_id: str = "default"
    ) -> RAGQueryResponse:
        """
        Execute a RAG query against a collection.

        Flow: Embed query → Retrieve chunks → Build context → Generate answer
        """
        result = await rag_pipeline.query(
            question=request.question,
            collection_name=request.collection_name,
            model_id=request.model_id,
            top_k=request.top_k,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            score_threshold=request.score_threshold,
        )

        # Log usage
        await self._log_usage(user_id, "rag_query", model_id=request.model_id, metadata={
            "collection": request.collection_name,
            "sources_count": len(result.sources),
            "latency_ms": result.metadata.latency_ms,
            "tokens_total": result.metadata.tokens_total,
        })

        return RAGQueryResponse(
            answer=result.answer,
            sources=[
                RAGSourceResponse(
                    document_name=s.document_name,
                    chunk_index=s.chunk_index,
                    content=s.content,
                    relevance_score=s.relevance_score,
                )
                for s in result.sources
            ],
            model_id=result.model_id,
            query=request.question,
            collection_name=request.collection_name,
            metrics={
                "latency_ms": result.metadata.latency_ms,
                "tokens_input": result.metadata.tokens_input,
                "tokens_output": result.metadata.tokens_output,
                "tokens_total": result.metadata.tokens_total,
                "cost_usd": result.metadata.cost_usd,
                "sources_retrieved": len(result.sources),
            },
        )

    async def query_stream(
        self, request: RAGQueryRequest, user_id: str = "default"
    ) -> AsyncGenerator[str, None]:
        """Stream a RAG query response via SSE."""
        async for event in rag_pipeline.query_stream(
            question=request.question,
            collection_name=request.collection_name,
            model_id=request.model_id,
            top_k=request.top_k,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
        ):
            yield event

    # -----------------------------------------------------------
    # Utilities
    # -----------------------------------------------------------

    async def _log_usage(
        self,
        user_id: str,
        event_type: str,
        model_id: str | None = None,
        metadata: dict | None = None,
    ) -> None:
        """Log a usage event for analytics."""
        event = UsageEvent(
            user_id=user_id,
            event_type=event_type,
            model_id=model_id,
            latency_ms=metadata.get("latency_ms", 0) if metadata else 0,
            metadata=metadata or {},
        )
        await mongodb.usage_events.insert_one(event.model_dump())


# Singleton
rag_service = RAGService()
