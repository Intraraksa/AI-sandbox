"""
Analytics Service — Aggregates usage data for dashboard.
"""

from datetime import datetime, timezone, timedelta

from app.db.mongodb import mongodb
from app.models.analytics import (
    AnalyticsOverview,
    ModelUsageStats,
    UsageTimeSeries,
)


class AnalyticsService:
    """Service for analytics data aggregation."""

    async def get_overview(self, user_id: str = "default") -> AnalyticsOverview:
        """Get high-level dashboard stats."""
        now = datetime.now(timezone.utc)
        month_ago = now - timedelta(days=30)

        # Total queries
        total_queries = await mongodb.usage_events.count_documents(
            {"user_id": user_id}
        )

        # Avg latency
        pipeline = [
            {"$match": {"user_id": user_id}},
            {"$group": {
                "_id": None,
                "avg_latency": {"$avg": "$latency_ms"},
                "total_tokens": {"$sum": {"$add": ["$tokens_input", "$tokens_output"]}},
                "total_cost": {"$sum": "$cost_usd"},
            }},
        ]
        agg = await mongodb.usage_events.aggregate(pipeline).to_list(1)
        stats = agg[0] if agg else {}

        # Total documents
        total_docs = await mongodb.documents.count_documents({"user_id": user_id})

        return AnalyticsOverview(
            total_queries=total_queries,
            monthly_active_users=1,  # Single user for now
            avg_latency_ms=round(stats.get("avg_latency", 0), 1),
            total_documents=total_docs,
            total_tokens_used=stats.get("total_tokens", 0),
            total_cost_usd=round(stats.get("total_cost", 0), 4),
        )

    async def get_model_usage(self, user_id: str = "default") -> list[ModelUsageStats]:
        """Get usage breakdown per model."""
        pipeline = [
            {"$match": {"user_id": user_id, "model_id": {"$ne": None}}},
            {"$group": {
                "_id": "$model_id",
                "query_count": {"$sum": 1},
                "total_tokens": {"$sum": {"$add": ["$tokens_input", "$tokens_output"]}},
                "avg_latency": {"$avg": "$latency_ms"},
                "total_cost": {"$sum": "$cost_usd"},
            }},
            {"$sort": {"query_count": -1}},
        ]

        results = await mongodb.usage_events.aggregate(pipeline).to_list(20)

        total_queries = sum(r["query_count"] for r in results) or 1

        return [
            ModelUsageStats(
                model_id=r["_id"],
                query_count=r["query_count"],
                total_tokens=r["total_tokens"],
                avg_latency_ms=round(r["avg_latency"], 1),
                total_cost_usd=round(r["total_cost"], 4),
                percentage=round(r["query_count"] / total_queries * 100, 1),
            )
            for r in results
        ]

    async def get_usage_timeline(
        self, user_id: str = "default", days: int = 7
    ) -> list[UsageTimeSeries]:
        """Get daily usage for the last N days."""
        now = datetime.now(timezone.utc)
        start = now - timedelta(days=days)

        pipeline = [
            {"$match": {"user_id": user_id, "created_at": {"$gte": start}}},
            {"$group": {
                "_id": {
                    "$dateToString": {"format": "%Y-%m-%d", "date": "$created_at"}
                },
                "query_count": {"$sum": 1},
                "tokens_used": {"$sum": {"$add": ["$tokens_input", "$tokens_output"]}},
            }},
            {"$sort": {"_id": 1}},
        ]

        results = await mongodb.usage_events.aggregate(pipeline).to_list(days + 1)

        return [
            UsageTimeSeries(
                date=r["_id"],
                query_count=r["query_count"],
                tokens_used=r["tokens_used"],
            )
            for r in results
        ]


# Singleton
analytics_service = AnalyticsService()
