"""
Database connection management for Meta-Layer.
Handles AsyncPG connection pool lifecycle.
"""

import asyncpg
from typing import Optional

try:
    from .config import settings
except ImportError:
    from core.config import settings


class Database:
    """
    Manages AsyncPG connection pool.
    Used as a singleton throughout the application.
    """
    
    def __init__(self):
        self.pool: Optional[asyncpg.Pool] = None
        self.db_url = settings.DATABASE_URL
        print("[DB] Database manager initialized")
    
    async def connect(self):
        """
        Create connection pool.
        Called during application startup.
        """
        print("[DB] Attempting to connect to database...")
        if not self.pool:
            try:
                self.pool = await asyncpg.create_pool(
                    dsn=self.db_url,
                    min_size=1,
                    max_size=10
                )
                print("[DB] Database connection pool created successfully")
            except Exception as e:
                print(f"[DB] ERROR: Failed to create connection pool: {e}")
                self.pool = None
                raise
    
    async def disconnect(self):
        """
        Close connection pool.
        Called during application shutdown.
        """
        print("[DB] Closing database connection pool...")
        if self.pool:
            await self.pool.close()
            self.pool = None
            print("[DB] Connection pool closed")
    
    async def acquire(self):
        """
        Acquire a connection from the pool.
        Use with async context manager.
        """
        if not self.pool:
            raise Exception("Database not connected")
        return self.pool.acquire()
    
    def is_connected(self) -> bool:
        """Check if database is connected."""
        return self.pool is not None


# Singleton database instance
db = Database()
