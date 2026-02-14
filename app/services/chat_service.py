"""
Chat Service — Orchestrates multi-model chat conversations.

Handles conversation persistence, multi-model routing,
and usage event logging.
"""

from datetime import datetime, timezone
from typing import AsyncGenerator
from bson import ObjectId

from app.core.llm_router import llm_router, LLMResponse
from app.db.mongodb import mongodb
from app.models.chat import (
    ChatRequest,
    ChatResponse,
    MultiChatResponse,
    ChatMessage,
    Conversation,
    ConversationSummary,
    MessageMetadata,
)
from app.models.analytics import UsageEvent


class ChatService:
    """Service layer for chat operations."""

    # -----------------------------------------------------------
    # Conversations CRUD
    # -----------------------------------------------------------

    async def get_conversations(
        self, user_id: str = "default", limit: int = 50
    ) -> list[ConversationSummary]:
        """List user's conversations (most recent first)."""
        cursor = mongodb.conversations.find(
            {"user_id": user_id},
            {
                "_id": 1,
                "title": 1,
                "models": 1,
                "message_count": {"$size": "$messages"},
                "created_at": 1,
                "updated_at": 1,
            },
        ).sort("updated_at", -1).limit(limit)

        conversations = []
        async for doc in cursor:
            conversations.append(
                ConversationSummary(
                    id=str(doc["_id"]),
                    title=doc.get("title", "New Conversation"),
                    models=doc.get("models", []),
                    message_count=doc.get("message_count", 0),
                    created_at=doc.get("created_at", datetime.now(timezone.utc)),
                    updated_at=doc.get("updated_at", datetime.now(timezone.utc)),
                )
            )
        return conversations

    async def get_conversation(self, conversation_id: str) -> dict | None:
        """Get full conversation with messages."""
        doc = await mongodb.conversations.find_one({"_id": ObjectId(conversation_id)})
        if doc:
            doc["id"] = str(doc.pop("_id"))
        return doc

    async def delete_conversation(self, conversation_id: str) -> bool:
        """Delete a conversation."""
        result = await mongodb.conversations.delete_one(
            {"_id": ObjectId(conversation_id)}
        )
        return result.deleted_count > 0

    async def _get_or_create_conversation(
        self, conversation_id: str | None, user_id: str, model_ids: list[str]
    ) -> str:
        """Get existing or create new conversation, return conversation_id."""
        now = datetime.now(timezone.utc)

        if conversation_id:
            # Update existing conversation's model list and timestamp
            await mongodb.conversations.update_one(
                {"_id": ObjectId(conversation_id)},
                {
                    "$addToSet": {"models": {"$each": model_ids}},
                    "$set": {"updated_at": now},
                },
            )
            return conversation_id
        else:
            # Create new conversation
            doc = {
                "user_id": user_id,
                "title": "New Conversation",
                "models": model_ids,
                "messages": [],
                "created_at": now,
                "updated_at": now,
            }
            result = await mongodb.conversations.insert_one(doc)
            return str(result.inserted_id)

    async def _save_message(self, conversation_id: str, message: dict) -> None:
        """Append a message to a conversation."""
        now = datetime.now(timezone.utc)
        await mongodb.conversations.update_one(
            {"_id": ObjectId(conversation_id)},
            {
                "$push": {"messages": message},
                "$set": {"updated_at": now},
            },
        )

    async def _auto_title(self, conversation_id: str, user_message: str) -> None:
        """Set conversation title from first message (truncated)."""
        title = user_message[:80].strip()
        if len(user_message) > 80:
            title += "..."
        await mongodb.conversations.update_one(
            {"_id": ObjectId(conversation_id), "title": "New Conversation"},
            {"$set": {"title": title}},
        )

    async def _log_usage(self, user_id: str, model_id: str, metadata: MessageMetadata) -> None:
        """Log usage event for analytics."""
        event = UsageEvent(
            user_id=user_id,
            event_type="chat",
            model_id=model_id,
            tokens_input=metadata.tokens_input,
            tokens_output=metadata.tokens_output,
            latency_ms=metadata.latency_ms,
            cost_usd=metadata.cost_usd,
        )
        await mongodb.usage_events.insert_one(event.model_dump())

    # -----------------------------------------------------------
    # Chat Execution
    # -----------------------------------------------------------

    async def chat(self, request: ChatRequest, user_id: str = "default") -> MultiChatResponse:
        """
        Send a message to one or more models and return all responses.

        Flow:
        1. Get or create conversation
        2. Save user message
        3. Route to selected models (parallel)
        4. Save each model's response
        5. Log usage events
        6. Return all responses
        """
        # 1. Conversation
        conversation_id = await self._get_or_create_conversation(
            request.conversation_id, user_id, request.model_ids
        )

        # 2. Save user message
        user_msg = ChatMessage(role="user", content=request.message)
        await self._save_message(conversation_id, user_msg.model_dump())
        await self._auto_title(conversation_id, request.message)

        # 3. Route to models (concurrent)
        llm_responses: list[LLMResponse] = await llm_router.generate_multi(
            prompt=request.message,
            model_ids=request.model_ids,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            system_prompt=request.system_prompt,
        )

        # 4 & 5. Save responses and log usage
        chat_responses = []
        for resp in llm_responses:
            # Save assistant message
            assistant_msg = ChatMessage(
                role="assistant",
                content=resp.content,
                model_id=resp.model_id,
                metadata=resp.metadata,
            )
            await self._save_message(conversation_id, assistant_msg.model_dump())

            # Log usage
            await self._log_usage(user_id, resp.model_id, resp.metadata)

            chat_responses.append(
                ChatResponse(
                    model_id=resp.model_id,
                    content=resp.content,
                    metadata=resp.metadata,
                    conversation_id=conversation_id,
                )
            )

        return MultiChatResponse(
            conversation_id=conversation_id,
            responses=chat_responses,
        )

    async def chat_stream(
        self,
        request: ChatRequest,
        user_id: str = "default",
    ) -> AsyncGenerator[str, None]:
        """
        Stream a response from a single model.

        Yields SSE-formatted events:
          data: {"model_id": "...", "chunk": "...", "done": false}
          data: {"model_id": "...", "chunk": "", "done": true, "metadata": {...}}
        """
        import json
        import time

        model_id = request.model_ids[0]  # Streaming supports single model

        # Get/create conversation
        conversation_id = await self._get_or_create_conversation(
            request.conversation_id, user_id, [model_id]
        )

        # Save user message
        user_msg = ChatMessage(role="user", content=request.message)
        await self._save_message(conversation_id, user_msg.model_dump())
        await self._auto_title(conversation_id, request.message)

        # Stream
        full_content = ""
        start_time = time.time()

        async for chunk in llm_router.generate_stream(
            prompt=request.message,
            model_id=model_id,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            system_prompt=request.system_prompt,
        ):
            full_content += chunk
            yield f"data: {json.dumps({'model_id': model_id, 'chunk': chunk, 'done': False, 'conversation_id': conversation_id})}\n\n"

        latency_ms = int((time.time() - start_time) * 1000)

        # Estimate tokens
        tokens_in = len(request.message.split()) * 2
        tokens_out = len(full_content.split()) * 2

        metadata = MessageMetadata(
            latency_ms=latency_ms,
            tokens_input=tokens_in,
            tokens_output=tokens_out,
            tokens_total=tokens_in + tokens_out,
            cost_usd=0.0,
            model_id=model_id,
        )

        # Save complete response
        assistant_msg = ChatMessage(
            role="assistant",
            content=full_content,
            model_id=model_id,
            metadata=metadata,
        )
        await self._save_message(conversation_id, assistant_msg.model_dump())
        await self._log_usage(user_id, model_id, metadata)

        # Final event
        yield f"data: {json.dumps({'model_id': model_id, 'chunk': '', 'done': True, 'conversation_id': conversation_id, 'metadata': metadata.model_dump()})}\n\n"


# Singleton
chat_service = ChatService()
