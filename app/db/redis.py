"""
Redis connection manager for caching and rate limiting.
"""

import redis.asyncio as aioredis
from app.config import settings


class RedisManager:
    """Async Redis connection manager."""

    client: aioredis.Redis | None = None

    async def connect(self) -> None:
        """Establish Redis connection."""
        self.client = aioredis.from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=True,
        )
        await self.client.ping()
        print("✅ Redis connected")

    async def disconnect(self) -> None:
        """Close Redis connection."""
        if self.client:
            await self.client.close()
            print("🔌 Redis disconnected")

    async def get(self, key: str) -> str | None:
        """Get value by key."""
        return await self.client.get(key)

    async def set(self, key: str, value: str, expire: int = 3600) -> None:
        """Set value with expiration (default 1 hour)."""
        await self.client.set(key, value, ex=expire)

    async def incr(self, key: str) -> int:
        """Increment counter."""
        return await self.client.incr(key)

    async def expire(self, key: str, seconds: int) -> None:
        """Set TTL on key."""
        await self.client.expire(key, seconds)

    async def ttl(self, key: str) -> int:
        """Get TTL of key."""
        return await self.client.ttl(key)


# Singleton instance
redis_manager = RedisManager()
