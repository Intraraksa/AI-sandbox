"""
Chat API Routes — Multi-model chat with streaming support.

Endpoints:
  POST /chat/completions       — Send to multiple models (sync)
  POST /chat/completions/stream — Stream from single model (SSE)
  GET  /chat/conversations      — List conversations
  GET  /chat/conversations/{id} — Get conversation
  DELETE /chat/conversations/{id} — Delete conversation
  GET  /chat/models             — List available models
"""

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.models.chat import (
    ChatRequest,
    MultiChatResponse,
    ConversationSummary,
    ModelsResponse,
)
from app.services.chat_service import chat_service
from app.core.llm_router import llm_router

router = APIRouter(prefix="/chat", tags=["Chat"])


@router.post("/completions", response_model=MultiChatResponse)
async def chat_completions(request: ChatRequest):
    """
    Send a message to one or more models and get all responses.

    Runs all models concurrently for fast comparison.
    Creates a new conversation if conversation_id is not provided.
    """
    try:
        result = await chat_service.chat(request)
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Chat error: {str(e)}")


@router.post("/completions/stream")
async def chat_completions_stream(request: ChatRequest):
    """
    Stream a response from a single model via Server-Sent Events.

    Use the first model_id in the list. SSE format:
      data: {"model_id": "...", "chunk": "...", "done": false}
      data: {"model_id": "...", "chunk": "", "done": true, "metadata": {...}}
    """
    if not request.model_ids:
        raise HTTPException(status_code=400, detail="At least one model_id required")

    return StreamingResponse(
        chat_service.chat_stream(request),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/conversations", response_model=list[ConversationSummary])
async def list_conversations(limit: int = 50):
    """List all conversations for the current user (most recent first)."""
    return await chat_service.get_conversations(limit=limit)


@router.get("/conversations/{conversation_id}")
async def get_conversation(conversation_id: str):
    """Get a full conversation with all messages."""
    conversation = await chat_service.get_conversation(conversation_id)
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conversation


@router.delete("/conversations/{conversation_id}")
async def delete_conversation(conversation_id: str):
    """Delete a conversation."""
    deleted = await chat_service.delete_conversation(conversation_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"status": "deleted", "conversation_id": conversation_id}


@router.get("/models", response_model=ModelsResponse)
async def list_models():
    """List all available LLM models and their status."""
    models = llm_router.get_available_models()
    active = [m.provider for m in models if m.is_available]
    return ModelsResponse(
        models=models,
        active_providers=list(set(active)),
    )
