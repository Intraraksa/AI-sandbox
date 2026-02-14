"""
RAG Pipeline — Retrieval-Augmented Generation Engine.

Flow:
  Query → Embed → Retrieve from ChromaDB → Rerank → Build context → LLM Generate → Return + sources

Inspired by Thomson Reuters CoCounsel's document analysis pipeline,
where AI retrieves from authoritative content and generates cited responses.
"""

from dataclasses import dataclass, field

from app.core.embeddings import embedding_provider
from app.core.llm_router import llm_router
from app.db.chromadb import chroma_manager
from app.models.chat import MessageMetadata


@dataclass
class RetrievedSource:
    """A single source retrieved from the vector store."""
    document_name: str = ""
    chunk_id: str = ""
    chunk_index: int = 0
    content: str = ""
    relevance_score: float = 0.0
    metadata: dict = field(default_factory=dict)


@dataclass
class RAGResponse:
    """Complete RAG response with answer and sources."""
    answer: str = ""
    sources: list[RetrievedSource] = field(default_factory=list)
    model_id: str = ""
    metadata: MessageMetadata = field(default_factory=MessageMetadata)
    query: str = ""
    collection_name: str = ""


# ============================================================
# RAG Prompt Templates
# ============================================================

RAG_SYSTEM_PROMPT = """You are a knowledgeable AI assistant with access to a curated knowledge base. 
Your role is to provide accurate, well-sourced answers based on the retrieved context.

IMPORTANT RULES:
1. Base your answer ONLY on the provided context. Do not use prior knowledge.
2. If the context doesn't contain enough information, say so clearly.
3. Reference specific sources by their document name when making claims.
4. Be precise and factual. Avoid speculation.
5. If sources contain conflicting information, acknowledge the discrepancy.
"""

RAG_USER_TEMPLATE = """Based on the following context, answer the question.

CONTEXT:
{context}

QUESTION: {question}

Provide a comprehensive answer with references to the source documents. If the context doesn't contain sufficient information to answer fully, explain what's missing."""


# ============================================================
# RAG Pipeline
# ============================================================

class RAGPipeline:
    """
    Retrieval-Augmented Generation pipeline.

    Components:
    1. Embedding: Convert query to vector
    2. Retrieval: Find similar chunks in ChromaDB
    3. Reranking: Score and filter results
    4. Generation: Build prompt with context and generate answer
    """

    async def retrieve(
        self,
        query: str,
        collection_name: str,
        top_k: int = 5,
        score_threshold: float = 0.0,
    ) -> list[RetrievedSource]:
        """
        Retrieve relevant document chunks from the vector store.

        Args:
            query: User's question
            collection_name: ChromaDB collection to search
            top_k: Number of results to retrieve
            score_threshold: Minimum relevance score (0-1, cosine similarity)

        Returns:
            List of RetrievedSource sorted by relevance
        """
        # Embed the query
        query_embedding = await embedding_provider.embed_query(query)

        # Search ChromaDB
        results = chroma_manager.query(
            collection_name=collection_name,
            query_embeddings=[query_embedding],
            n_results=top_k,
        )

        if not results or not results.get("ids") or not results["ids"][0]:
            return []

        # Parse results into RetrievedSource objects
        sources = []
        ids = results["ids"][0]
        documents = results["documents"][0] if results.get("documents") else [""] * len(ids)
        metadatas = results["metadatas"][0] if results.get("metadatas") else [{}] * len(ids)
        distances = results["distances"][0] if results.get("distances") else [1.0] * len(ids)

        for i, (chunk_id, content, meta, distance) in enumerate(
            zip(ids, documents, metadatas, distances)
        ):
            # ChromaDB returns distances (lower = better), convert to similarity
            # Cosine distance → similarity: similarity = 1 - distance
            similarity = max(0.0, 1.0 - distance)

            if similarity < score_threshold:
                continue

            sources.append(
                RetrievedSource(
                    document_name=meta.get("source", "Unknown"),
                    chunk_id=chunk_id,
                    chunk_index=meta.get("chunk_index", i),
                    content=content,
                    relevance_score=round(similarity, 4),
                    metadata=meta,
                )
            )

        # Sort by relevance (highest first)
        sources.sort(key=lambda s: s.relevance_score, reverse=True)

        return sources

    def _build_context(self, sources: list[RetrievedSource]) -> str:
        """Build context string from retrieved sources."""
        if not sources:
            return "No relevant documents found."

        context_parts = []
        for i, src in enumerate(sources, 1):
            context_parts.append(
                f"[Source {i}: {src.document_name} (chunk {src.chunk_index}, "
                f"relevance: {src.relevance_score:.2f})]\n{src.content}"
            )

        return "\n\n---\n\n".join(context_parts)

    async def query(
        self,
        question: str,
        collection_name: str,
        model_id: str = "gpt-4o",
        top_k: int = 5,
        temperature: float = 0.3,
        max_tokens: int = 2048,
        score_threshold: float = 0.0,
    ) -> RAGResponse:
        """
        Full RAG pipeline: Retrieve → Build context → Generate answer.

        Args:
            question: User's question
            collection_name: ChromaDB collection to search
            model_id: LLM to use for generation
            top_k: Number of sources to retrieve
            temperature: LLM temperature (lower = more factual)
            max_tokens: Max tokens for generation
            score_threshold: Minimum similarity score for sources

        Returns:
            RAGResponse with answer, sources, and metadata
        """
        # 1. Retrieve relevant sources
        sources = await self.retrieve(
            query=question,
            collection_name=collection_name,
            top_k=top_k,
            score_threshold=score_threshold,
        )

        # 2. Build context
        context = self._build_context(sources)

        # 3. Build RAG prompt
        user_prompt = RAG_USER_TEMPLATE.format(
            context=context,
            question=question,
        )

        # 4. Generate answer
        response = await llm_router.generate(
            prompt=user_prompt,
            model_id=model_id,
            temperature=temperature,
            max_tokens=max_tokens,
            system_prompt=RAG_SYSTEM_PROMPT,
        )

        return RAGResponse(
            answer=response.content,
            sources=sources,
            model_id=model_id,
            metadata=response.metadata,
            query=question,
            collection_name=collection_name,
        )

    async def query_stream(
        self,
        question: str,
        collection_name: str,
        model_id: str = "gpt-4o",
        top_k: int = 5,
        temperature: float = 0.3,
        max_tokens: int = 2048,
    ):
        """
        Streaming RAG query — returns sources first, then streams answer.

        Yields:
            JSON strings for SSE events
        """
        import json

        # 1. Retrieve sources
        sources = await self.retrieve(
            query=question,
            collection_name=collection_name,
            top_k=top_k,
        )

        # Yield sources first
        sources_data = [
            {
                "document_name": s.document_name,
                "chunk_index": s.chunk_index,
                "content": s.content[:300],  # Truncate for streaming
                "relevance_score": s.relevance_score,
            }
            for s in sources
        ]
        yield f"data: {json.dumps({'type': 'sources', 'sources': sources_data})}\n\n"

        # 2. Build context and prompt
        context = self._build_context(sources)
        user_prompt = RAG_USER_TEMPLATE.format(context=context, question=question)

        # 3. Stream generation
        async for chunk in llm_router.generate_stream(
            prompt=user_prompt,
            model_id=model_id,
            temperature=temperature,
            max_tokens=max_tokens,
            system_prompt=RAG_SYSTEM_PROMPT,
        ):
            yield f"data: {json.dumps({'type': 'chunk', 'content': chunk})}\n\n"

        # 4. Done event
        yield f"data: {json.dumps({'type': 'done'})}\n\n"


# Singleton
rag_pipeline = RAGPipeline()
