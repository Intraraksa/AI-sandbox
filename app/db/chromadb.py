"""
ChromaDB connection manager for vector store operations.

Handles collection management, document embedding storage,
and similarity search for RAG pipeline.
"""

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.config import settings


class ChromaManager:
    """Async-compatible ChromaDB connection manager."""

    client: chromadb.HttpClient | None = None

    def connect(self) -> None:
        """Establish ChromaDB connection."""
        self.client = chromadb.HttpClient(
            host=settings.chroma_host,
            port=settings.chroma_port,
            settings=ChromaSettings(
                anonymized_telemetry=False,
            ),
        )
        # Verify connection
        heartbeat = self.client.heartbeat()
        print(f"✅ ChromaDB connected (heartbeat: {heartbeat})")

    def disconnect(self) -> None:
        """Close ChromaDB connection."""
        self.client = None
        print("🔌 ChromaDB disconnected")

    # -----------------------------------------------------------
    # Collection Operations
    # -----------------------------------------------------------

    def get_or_create_collection(self, name: str) -> chromadb.Collection:
        """Get or create a ChromaDB collection."""
        return self.client.get_or_create_collection(
            name=name,
            metadata={"hnsw:space": "cosine"},
        )

    def get_collection(self, name: str) -> chromadb.Collection | None:
        """Get an existing collection by name."""
        try:
            return self.client.get_collection(name=name)
        except Exception:
            return None

    def list_collections(self) -> list[dict]:
        """List all collections with metadata."""
        collections = self.client.list_collections()
        result = []
        for col in collections:
            result.append({
                "name": col.name,
                "count": col.count(),
                "metadata": col.metadata or {},
            })
        return result

    def delete_collection(self, name: str) -> bool:
        """Delete a collection."""
        try:
            self.client.delete_collection(name=name)
            return True
        except Exception:
            return False

    # -----------------------------------------------------------
    # Document Operations
    # -----------------------------------------------------------

    def add_documents(
        self,
        collection_name: str,
        ids: list[str],
        documents: list[str],
        metadatas: list[dict] | None = None,
        embeddings: list[list[float]] | None = None,
    ) -> None:
        """
        Add documents to a collection.

        If embeddings are provided, use them directly.
        Otherwise, ChromaDB will use its default embedding function.
        """
        collection = self.get_or_create_collection(collection_name)

        kwargs = {
            "ids": ids,
            "documents": documents,
        }
        if metadatas:
            kwargs["metadatas"] = metadatas
        if embeddings:
            kwargs["embeddings"] = embeddings

        collection.add(**kwargs)

    def query(
        self,
        collection_name: str,
        query_texts: list[str] | None = None,
        query_embeddings: list[list[float]] | None = None,
        n_results: int = 5,
        where: dict | None = None,
    ) -> dict:
        """
        Query a collection for similar documents.

        Returns:
            dict with keys: ids, documents, metadatas, distances
        """
        collection = self.get_collection(collection_name)
        if not collection:
            return {"ids": [], "documents": [], "metadatas": [], "distances": []}

        kwargs = {"n_results": n_results}
        if query_texts:
            kwargs["query_texts"] = query_texts
        if query_embeddings:
            kwargs["query_embeddings"] = query_embeddings
        if where:
            kwargs["where"] = where

        return collection.query(**kwargs)

    def delete_documents(self, collection_name: str, ids: list[str]) -> None:
        """Delete specific documents from a collection."""
        collection = self.get_collection(collection_name)
        if collection:
            collection.delete(ids=ids)

    def get_collection_count(self, collection_name: str) -> int:
        """Get document count for a collection."""
        collection = self.get_collection(collection_name)
        return collection.count() if collection else 0


# Singleton instance
chroma_manager = ChromaManager()
