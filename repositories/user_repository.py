"""
User Repository - User CRUD operations.
"""

from typing import Optional

try:
    from core.database import db
except ImportError:
    from ..core.database import db


class UserRepository:
    """Repository for user-related database operations."""
    
    @staticmethod
    async def get_by_email(email: str) -> Optional[int]:
        """
        Get user ID by email address.
        
        Args:
            email: User's email address
            
        Returns:
            User ID if found, None otherwise
        """
        if not db.pool:
            raise Exception("Database not connected")
        
        async with db.pool.acquire() as conn:
            row = await conn.fetchrow("SELECT id FROM users WHERE email = $1", email)
            return row['id'] if row else None
    
    @staticmethod
    async def get_or_create(email: str, name: str = None) -> int:
        """
        Get existing user or create new one.
        
        Args:
            email: User's email address
            name: Optional user name (defaults to email prefix)
            
        Returns:
            User ID (existing or newly created)
        """
        if not db.pool:
            raise Exception("Database not connected")
        
        async with db.pool.acquire() as conn:
            # Check if user exists
            row = await conn.fetchrow("SELECT id FROM users WHERE email = $1", email)
            if row:
                return row['id']
            
            # Create new user
            row = await conn.fetchrow(
                "INSERT INTO users (name, email) VALUES ($1, $2) RETURNING id",
                name or email.split('@')[0],
                email
            )
            return row['id']
