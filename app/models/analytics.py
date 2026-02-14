"""
Data models for Usage Events & Analytics.
"""

from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, Field
import uuid


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class UsageEvent(BaseModel):
    """A single usage event for analytics tracking."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str = "default"
    event_type: str  # "chat" | "rag_query" | "chain_run" | "doc_upload"
    model_id: Optional[str] = None
    tokens_input: int = 0
    tokens_output: int = 0
    latency_ms: int = 0
    cost_usd: float = 0.0
    metadata: dict = {}
    created_at: datetime = Field(default_factory=utc_now)


class AnalyticsOverview(BaseModel):
    """Dashboard overview stats."""
    total_queries: int = 0
    monthly_active_users: int = 0
    avg_latency_ms: float = 0.0
    total_documents: int = 0
    total_tokens_used: int = 0
    total_cost_usd: float = 0.0


class ModelUsageStats(BaseModel):
    """Usage breakdown per model."""
    model_id: str
    query_count: int
    total_tokens: int
    avg_latency_ms: float
    total_cost_usd: float
    percentage: float


class UsageTimeSeries(BaseModel):
    """Usage data point for time-series charts."""
    date: str
    query_count: int
    tokens_used: int
