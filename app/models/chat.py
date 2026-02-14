"""
Data models for Chat & Conversations.
"""

from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, Field
import uuid


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid.uuid4())


# ============================================================
# LLM Model Registry
# ============================================================

class LLMModelInfo(BaseModel):
    """Available LLM model information."""
    id: str
    name: str
    provider: str
    description: str = ""
    max_tokens: int = 4096
    supports_streaming: bool = True
    is_available: bool = False


# ============================================================
# Chat Messages
# ============================================================

class MessageMetadata(BaseModel):
    """Metadata for an assistant response."""
    latency_ms: int = 0
    tokens_input: int = 0
    tokens_output: int = 0
    tokens_total: int = 0
    cost_usd: float = 0.0
    model_id: str = ""


class ChatMessage(BaseModel):
    """A single message in a conversation."""
    id: str = Field(default_factory=new_id)
    role: str  # "user" | "assistant" | "system"
    content: str
    model_id: Optional[str] = None
    metadata: Optional[MessageMetadata] = None
    created_at: datetime = Field(default_factory=utc_now)


class Conversation(BaseModel):
    """A conversation containing messages across models."""
    id: str = Field(default_factory=new_id)
    user_id: str = "default"
    title: str = "New Conversation"
    models: list[str] = []
    messages: list[ChatMessage] = []
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


# ============================================================
# API Request / Response Schemas
# ============================================================

class ChatRequest(BaseModel):
    """Request to send a message to one or more models."""
    message: str
    model_ids: list[str]  # ["gpt-4o", "gemini-pro"]
    conversation_id: Optional[str] = None
    temperature: float = 0.7
    max_tokens: int = 2048
    system_prompt: Optional[str] = None
    stream: bool = False


class ChatResponse(BaseModel):
    """Response from a single model."""
    model_id: str
    content: str
    metadata: MessageMetadata
    conversation_id: str


class MultiChatResponse(BaseModel):
    """Response from multiple models."""
    conversation_id: str
    responses: list[ChatResponse]


class ConversationSummary(BaseModel):
    """Summary of a conversation for listing."""
    id: str
    title: str
    models: list[str]
    message_count: int
    created_at: datetime
    updated_at: datetime


class ModelsResponse(BaseModel):
    """List of available models."""
    models: list[LLMModelInfo]
    active_providers: list[str]
