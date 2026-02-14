"""
Analytics API Routes — Usage metrics and dashboard data.

Endpoints:
  GET /analytics/overview   — Dashboard summary stats
  GET /analytics/models     — Model usage breakdown
  GET /analytics/timeline   — Usage over time
"""

from fastapi import APIRouter

from app.models.analytics import AnalyticsOverview, ModelUsageStats, UsageTimeSeries
from app.services.analytics_service import analytics_service

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/overview", response_model=AnalyticsOverview)
async def get_overview():
    """Get high-level dashboard statistics."""
    return await analytics_service.get_overview()


@router.get("/models", response_model=list[ModelUsageStats])
async def get_model_usage():
    """Get usage breakdown per LLM model."""
    return await analytics_service.get_model_usage()


@router.get("/timeline", response_model=list[UsageTimeSeries])
async def get_usage_timeline(days: int = 7):
    """Get daily usage for the last N days."""
    return await analytics_service.get_usage_timeline(days=days)
