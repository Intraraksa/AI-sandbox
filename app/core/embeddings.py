"""
Embedding Provider — Abstraction layer for document & query embeddings.

Supports:
- OpenAI text-embedding-3-small / text-embedding-3-large
- Local SentenceTransformers (free, no API key needed)

Pattern: Strategy pattern — swap providers via config without code changes.
"""

from abc import ABC, abstractmethod

from app.config import settings


class EmbeddingProvider(ABC):
    """Abstract base class for embedding providers."""

    @abstractmethod
    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed a list of documents."""
        ...

    @abstractmethod
    async def embed_query(self, text: str) -> list[float]:
        """Embed a single query."""
        ...

    @property
    @abstractmethod
    def dimension(self) -> int:
        """Return the embedding dimension size."""
        ...


class OpenAIEmbedding(EmbeddingProvider):
    """OpenAI embedding provider."""

    def __init__(self, model: str = "text-embedding-3-small"):
        self.model = model
        self._client = None
        self._dimensions = {
            "text-embedding-3-small": 1536,
            "text-embedding-3-large": 3072,
            "text-embedding-ada-002": 1536,
        }

    def _get_client(self):
        if self._client is None:
            from openai import AsyncOpenAI
            self._client = AsyncOpenAI(api_key=settings.openai_api_key)
        return self._client

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed documents using OpenAI API (batched)."""
        client = self._get_client()

        # OpenAI supports batch embedding, but limit batch size
        all_embeddings = []
        batch_size = 100

        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            # Clean texts - OpenAI rejects empty strings
            batch = [t.strip() or " " for t in batch]

            response = await client.embeddings.create(
                model=self.model,
                input=batch,
            )
            batch_embeddings = [item.embedding for item in response.data]
            all_embeddings.extend(batch_embeddings)

        return all_embeddings

    async def embed_query(self, text: str) -> list[float]:
        """Embed a single query."""
        result = await self.embed_documents([text])
        return result[0]

    @property
    def dimension(self) -> int:
        return self._dimensions.get(self.model, 1536)


class LocalEmbedding(EmbeddingProvider):
    """Local SentenceTransformers embedding provider (free, no API key)."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        self.model_name = model_name
        self._model = None

    def _get_model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self.model_name)
        return self._model

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed documents using local model."""
        import asyncio

        model = self._get_model()
        # Run in executor to avoid blocking
        loop = asyncio.get_event_loop()
        embeddings = await loop.run_in_executor(
            None, lambda: model.encode(texts, show_progress_bar=False).tolist()
        )
        return embeddings

    async def embed_query(self, text: str) -> list[float]:
        """Embed a single query."""
        result = await self.embed_documents([text])
        return result[0]

    @property
    def dimension(self) -> int:
        dims = {
            "all-MiniLM-L6-v2": 384,
            "all-mpnet-base-v2": 768,
            "all-MiniLM-L12-v2": 384,
        }
        return dims.get(self.model_name, 384)


# ============================================================
# Factory — Get configured embedding provider
# ============================================================

def get_embedding_provider() -> EmbeddingProvider:
    """
    Get the configured embedding provider.

    Uses settings.embedding_provider to determine which provider to use:
    - "openai": OpenAI API embeddings (requires API key)
    - "local": Local SentenceTransformers (free)
    """
    if settings.embedding_provider == "openai" and settings.openai_api_key:
        return OpenAIEmbedding(model=settings.embedding_model)
    else:
        # Fallback to local embeddings (no API key needed)
        print("ℹ️  Using local embeddings (SentenceTransformers)")
        return LocalEmbedding()


# Default provider instance
embedding_provider = get_embedding_provider()
