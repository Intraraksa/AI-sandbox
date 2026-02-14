"""
MongoDB connection manager using Motor (async driver).
"""

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from app.config import settings


class MongoDB:
    """Async MongoDB connection manager."""

    client: AsyncIOMotorClient | None = None
    db: AsyncIOMotorDatabase | None = None

    async def connect(self) -> None:
        """Establish MongoDB connection."""
        self.client = AsyncIOMotorClient(settings.mongodb_url)
        self.db = self.client[settings.mongodb_db]

        # Verify connection
        await self.client.admin.command("ping")
        print(f"✅ MongoDB connected: {settings.mongodb_db}")

        # Create indexes
        await self._create_indexes()

    async def disconnect(self) -> None:
        """Close MongoDB connection."""
        if self.client:
            self.client.close()
            print("🔌 MongoDB disconnected")

    async def _create_indexes(self) -> None:
        """Create database indexes for performance."""
        # Conversations
        await self.db.conversations.create_index("user_id")
        await self.db.conversations.create_index("updated_at")

        # Usage events
        await self.db.usage_events.create_index("user_id")
        await self.db.usage_events.create_index("created_at")
        await self.db.usage_events.create_index("event_type")
        await self.db.usage_events.create_index(
            [("user_id", 1), ("event_type", 1), ("created_at", -1)]
        )

        # Documents
        await self.db.documents.create_index("user_id")
        await self.db.documents.create_index("collection_id")
        await self.db.documents.create_index("status")
        await self.db.documents.create_index(
            [("user_id", 1), ("collection_name", 1), ("status", 1)]
        )

        # Chains
        await self.db.chains.create_index("user_id")

        # Chain runs
        await self.db.chain_runs.create_index("chain_id")
        await self.db.chain_runs.create_index("created_at")
        await self.db.chain_runs.create_index(
            [("chain_id", 1), ("created_at", -1)]
        )

        # Users
        await self.db.users.create_index("username", unique=True)
        await self.db.users.create_index("email", unique=True)
        await self.db.users.create_index("id", unique=True)

    # --- Collection accessors ---
    @property
    def conversations(self):
        return self.db.conversations

    @property
    def usage_events(self):
        return self.db.usage_events

    @property
    def documents(self):
        return self.db.documents

    @property
    def chains(self):
        return self.db.chains

    @property
    def users(self):
        return self.db.users


# Singleton instance
mongodb = MongoDB()
