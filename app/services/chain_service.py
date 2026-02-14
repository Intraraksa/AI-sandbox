"""
Chain Service — Orchestrates chain management and execution.

Handles:
- Chain CRUD (create, read, update, delete)
- Chain execution via the Chain Engine
- Run history tracking
- Usage event logging
- Pre-built chain templates
"""

from datetime import datetime, timezone
from typing import AsyncGenerator

from bson import ObjectId

from app.db.mongodb import mongodb
from app.core.chain_engine import chain_engine
from app.models.chain import (
    ChainConfig,
    ChainNode,
    ChainConnection,
    ChainCreateRequest,
    ChainUpdateRequest,
    ChainRunRequest,
    ChainRunResult,
    ChainSummary,
    ChainRunSummary,
)
from app.models.analytics import UsageEvent


class ChainService:
    """Service layer for chain operations."""

    # -----------------------------------------------------------
    # Chain CRUD
    # -----------------------------------------------------------

    async def create_chain(
        self, request: ChainCreateRequest, user_id: str = "default"
    ) -> ChainConfig:
        """Create a new chain configuration."""
        now = datetime.now(timezone.utc)
        chain = ChainConfig(
            user_id=user_id,
            name=request.name,
            description=request.description,
            nodes=request.nodes,
            connections=request.connections,
            created_at=now,
            updated_at=now,
        )

        doc = chain.model_dump()
        result = await mongodb.chains.insert_one(doc)
        chain.id = str(result.inserted_id)
        return chain

    async def list_chains(
        self, user_id: str = "default", limit: int = 50
    ) -> list[ChainSummary]:
        """List all chains for a user."""
        cursor = mongodb.chains.find(
            {"user_id": user_id}
        ).sort("updated_at", -1).limit(limit)

        chains = []
        async for doc in cursor:
            chains.append(
                ChainSummary(
                    id=str(doc["_id"]),
                    name=doc.get("name", "Untitled"),
                    description=doc.get("description", ""),
                    node_count=len(doc.get("nodes", [])),
                    connection_count=len(doc.get("connections", [])),
                    created_at=doc.get("created_at", datetime.now(timezone.utc)),
                    updated_at=doc.get("updated_at", datetime.now(timezone.utc)),
                )
            )
        return chains

    async def get_chain(self, chain_id: str) -> ChainConfig | None:
        """Get a chain by ID."""
        doc = await mongodb.chains.find_one({"_id": ObjectId(chain_id)})
        if not doc:
            return None

        doc["id"] = str(doc.pop("_id"))
        return ChainConfig(**doc)

    async def update_chain(
        self, chain_id: str, request: ChainUpdateRequest
    ) -> ChainConfig | None:
        """Update a chain configuration."""
        update_data = {"updated_at": datetime.now(timezone.utc)}

        if request.name is not None:
            update_data["name"] = request.name
        if request.description is not None:
            update_data["description"] = request.description
        if request.nodes is not None:
            update_data["nodes"] = [n.model_dump() for n in request.nodes]
        if request.connections is not None:
            update_data["connections"] = [c.model_dump() for c in request.connections]

        result = await mongodb.chains.update_one(
            {"_id": ObjectId(chain_id)},
            {"$set": update_data},
        )

        if result.modified_count == 0 and result.matched_count == 0:
            return None

        return await self.get_chain(chain_id)

    async def delete_chain(self, chain_id: str) -> bool:
        """Delete a chain and its run history."""
        # Delete run history
        await mongodb.db.chain_runs.delete_many({"chain_id": chain_id})

        # Delete chain
        result = await mongodb.chains.delete_one({"_id": ObjectId(chain_id)})
        return result.deleted_count > 0

    # -----------------------------------------------------------
    # Chain Execution
    # -----------------------------------------------------------

    async def run_chain(
        self, chain_id: str, request: ChainRunRequest, user_id: str = "default"
    ) -> ChainRunResult:
        """
        Execute a chain and save the run result.

        Flow:
        1. Load chain config
        2. Execute via chain engine
        3. Save run result to MongoDB
        4. Log usage event
        """
        # 1. Load chain
        chain = await self.get_chain(chain_id)
        if not chain:
            return ChainRunResult(
                chain_id=chain_id,
                status="error",
                final_output="Chain not found",
            )

        # 2. Execute
        result = await chain_engine.execute(chain, request.input_data)
        result.chain_id = chain_id

        # 3. Save run result
        run_doc = result.model_dump()
        run_doc["user_id"] = user_id
        await mongodb.db.chain_runs.insert_one(run_doc)

        # 4. Log usage
        await self._log_usage(user_id, chain_id, result)

        return result

    async def run_chain_stream(
        self, chain_id: str, request: ChainRunRequest, user_id: str = "default"
    ) -> AsyncGenerator[str, None]:
        """Stream chain execution progress via SSE."""
        chain = await self.get_chain(chain_id)
        if not chain:
            import json
            yield f"data: {json.dumps({'type': 'error', 'message': 'Chain not found'})}\n\n"
            return

        async for event in chain_engine.execute_stream(chain, request.input_data):
            yield event

    # -----------------------------------------------------------
    # Run History
    # -----------------------------------------------------------

    async def get_chain_runs(
        self, chain_id: str, limit: int = 20
    ) -> list[ChainRunSummary]:
        """Get execution history for a chain."""
        cursor = mongodb.db.chain_runs.find(
            {"chain_id": chain_id}
        ).sort("created_at", -1).limit(limit)

        runs = []
        async for doc in cursor:
            runs.append(
                ChainRunSummary(
                    id=str(doc.get("id", doc.get("_id", ""))),
                    chain_id=chain_id,
                    status=doc.get("status", "unknown"),
                    total_latency_ms=doc.get("total_latency_ms", 0),
                    total_tokens=doc.get("total_tokens", 0),
                    created_at=doc.get("created_at", datetime.now(timezone.utc)),
                )
            )
        return runs

    async def get_run_detail(self, run_id: str) -> dict | None:
        """Get detailed run result including per-node outputs."""
        doc = await mongodb.db.chain_runs.find_one({"id": run_id})
        if not doc:
            # Try by _id
            try:
                doc = await mongodb.db.chain_runs.find_one({"_id": ObjectId(run_id)})
            except Exception:
                return None

        if doc:
            doc["_id"] = str(doc.get("_id", ""))
        return doc

    # -----------------------------------------------------------
    # Templates — Pre-built chains
    # -----------------------------------------------------------

    def get_templates(self) -> list[dict]:
        """Return pre-built chain templates."""
        return [
            {
                "name": "Simple Q&A",
                "description": "Ask a question and get an answer from an LLM",
                "nodes": [
                    {"id": "n1", "type": "prompt", "label": "Question", "position": {"x": 60, "y": 120}, "config": {"template": "Answer this question clearly and concisely:\n\n{input}"}},
                    {"id": "n2", "type": "llm", "label": "LLM", "position": {"x": 340, "y": 120}, "config": {"model_id": "gpt-4o", "temperature": 0.7}},
                    {"id": "n3", "type": "output", "label": "Answer", "position": {"x": 620, "y": 120}, "config": {"format": "text"}},
                ],
                "connections": [
                    {"from_node": "n1", "to_node": "n2"},
                    {"from_node": "n2", "to_node": "n3"},
                ],
            },
            {
                "name": "RAG Pipeline",
                "description": "Retrieve documents and generate an answer with sources",
                "nodes": [
                    {"id": "n1", "type": "prompt", "label": "Question", "position": {"x": 60, "y": 80}, "config": {"template": "{input}"}},
                    {"id": "n2", "type": "retriever", "label": "Knowledge Base", "position": {"x": 60, "y": 220}, "config": {"collection_name": "default", "top_k": 5}},
                    {"id": "n3", "type": "prompt", "label": "Augmented Prompt", "position": {"x": 340, "y": 150}, "config": {"template": "Based on the following context, answer the question.\n\nContext:\n{accumulated}\n\nQuestion: {input}"}},
                    {"id": "n4", "type": "llm", "label": "Generate", "position": {"x": 620, "y": 150}, "config": {"model_id": "gpt-4o", "temperature": 0.3}},
                    {"id": "n5", "type": "output", "label": "Answer", "position": {"x": 900, "y": 150}, "config": {"format": "markdown"}},
                ],
                "connections": [
                    {"from_node": "n1", "to_node": "n3"},
                    {"from_node": "n2", "to_node": "n3"},
                    {"from_node": "n3", "to_node": "n4"},
                    {"from_node": "n4", "to_node": "n5"},
                ],
            },
            {
                "name": "Summarize & Translate",
                "description": "Summarize text then translate to another language",
                "nodes": [
                    {"id": "n1", "type": "prompt", "label": "Summarize", "position": {"x": 60, "y": 120}, "config": {"template": "Summarize the following text in 3-4 sentences:\n\n{input}"}},
                    {"id": "n2", "type": "llm", "label": "Summarizer", "position": {"x": 340, "y": 120}, "config": {"model_id": "gpt-4o-mini", "temperature": 0.3}},
                    {"id": "n3", "type": "prompt", "label": "Translate", "position": {"x": 620, "y": 120}, "config": {"template": "Translate the following summary to Thai:\n\n{accumulated}"}},
                    {"id": "n4", "type": "llm", "label": "Translator", "position": {"x": 900, "y": 120}, "config": {"model_id": "gemini-pro", "temperature": 0.3}},
                    {"id": "n5", "type": "output", "label": "Result", "position": {"x": 1180, "y": 120}, "config": {"format": "text"}},
                ],
                "connections": [
                    {"from_node": "n1", "to_node": "n2"},
                    {"from_node": "n2", "to_node": "n3"},
                    {"from_node": "n3", "to_node": "n4"},
                    {"from_node": "n4", "to_node": "n5"},
                ],
            },
            {
                "name": "Conditional Router",
                "description": "Route to different models based on content",
                "nodes": [
                    {"id": "n1", "type": "prompt", "label": "Input", "position": {"x": 60, "y": 150}, "config": {"template": "{input}"}},
                    {"id": "n2", "type": "condition", "label": "Is Code?", "position": {"x": 300, "y": 150}, "config": {"condition_type": "contains", "value": "code"}},
                    {"id": "n3", "type": "llm", "label": "Code Expert", "position": {"x": 560, "y": 60}, "config": {"model_id": "gpt-4o", "temperature": 0.2, "system_prompt": "You are an expert programmer."}},
                    {"id": "n4", "type": "llm", "label": "General AI", "position": {"x": 560, "y": 240}, "config": {"model_id": "gemini-pro", "temperature": 0.7}},
                    {"id": "n5", "type": "output", "label": "Result", "position": {"x": 820, "y": 60}, "config": {"format": "markdown"}},
                    {"id": "n6", "type": "output", "label": "Result", "position": {"x": 820, "y": 240}, "config": {"format": "text"}},
                ],
                "connections": [
                    {"from_node": "n1", "to_node": "n2"},
                    {"from_node": "n2", "to_node": "n3", "label": "true"},
                    {"from_node": "n2", "to_node": "n4", "label": "false"},
                    {"from_node": "n3", "to_node": "n5"},
                    {"from_node": "n4", "to_node": "n6"},
                ],
            },
        ]

    # -----------------------------------------------------------
    # Utilities
    # -----------------------------------------------------------

    async def _log_usage(
        self, user_id: str, chain_id: str, result: ChainRunResult
    ) -> None:
        """Log chain execution as usage event."""
        event = UsageEvent(
            user_id=user_id,
            event_type="chain_run",
            latency_ms=result.total_latency_ms,
            metadata={
                "chain_id": chain_id,
                "status": result.status,
                "node_count": len(result.node_results),
                "total_tokens": result.total_tokens,
                "total_cost_usd": result.total_cost_usd,
            },
        )
        await mongodb.usage_events.insert_one(event.model_dump())


# Singleton
chain_service = ChainService()
