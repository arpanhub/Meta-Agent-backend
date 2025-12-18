"""
Agent Repository for Meta Agent Backend.
Handles all database operations for agent records.
"""

import json
from typing import Optional, List, Dict, Any
from datetime import datetime
import uuid

from core.database import db


class AgentRepository:
    """
    Repository for agent CRUD operations.
    Uses asyncpg connection pool from core.database.
    """
    
    @staticmethod
    async def create_agent(
        user_id: int,
        name: str,
        description: Optional[str],
        instructions: str,
        tools: List[str],
        status: str = "pending"
    ) -> Dict[str, Any]:
        """
        Create a new agent record in the database.
        
        Args:
            user_id: Owner user ID
            name: Agent display name
            description: Agent description
            instructions: System prompt for the agent
            tools: List of tool names
            status: Initial status (default: pending)
            
        Returns:
            Created agent record as dict
        """
        agent_id = str(uuid.uuid4())
        tools_json = json.dumps(tools)
        
        async with db.pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                INSERT INTO agents (agent_id, user_id, name, description, instructions, tools, status)
                VALUES ($1, $2, $3, $4, $5, $6::jsonb, $7)
                RETURNING agent_id, user_id, name, description, instructions, tools, status, created_at, updated_at
                """,
                agent_id, user_id, name, description, instructions, tools_json, status
            )
            
            return AgentRepository._row_to_dict(row)
    
    @staticmethod
    async def get_agent(agent_id: str) -> Optional[Dict[str, Any]]:
        """
        Get an agent by ID.
        
        Args:
            agent_id: UUID of the agent
            
        Returns:
            Agent record as dict, or None if not found
        """
        async with db.pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT agent_id, user_id, name, description, instructions, tools, status, created_at, updated_at
                FROM agents
                WHERE agent_id = $1
                """,
                agent_id
            )
            
            if row:
                return AgentRepository._row_to_dict(row)
            return None
    
    @staticmethod
    async def get_agent_by_user(agent_id: str, user_id: int) -> Optional[Dict[str, Any]]:
        """
        Get an agent by ID, verifying ownership.
        
        Args:
            agent_id: UUID of the agent
            user_id: Expected owner user ID
            
        Returns:
            Agent record as dict, or None if not found or not owned by user
        """
        async with db.pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT agent_id, user_id, name, description, instructions, tools, status, created_at, updated_at
                FROM agents
                WHERE agent_id = $1 AND user_id = $2
                """,
                agent_id, user_id
            )
            
            if row:
                return AgentRepository._row_to_dict(row)
            return None
    
    @staticmethod
    async def list_agents_by_user(
        user_id: int,
        status: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """
        List agents belonging to a user.
        
        Args:
            user_id: Owner user ID
            status: Optional status filter (None = all statuses)
            limit: Maximum number of results
            offset: Pagination offset
            
        Returns:
            List of agent records
        """
        async with db.pool.acquire() as conn:
            if status and status != "all":
                rows = await conn.fetch(
                    """
                    SELECT agent_id, user_id, name, description, instructions, tools, status, created_at, updated_at
                    FROM agents
                    WHERE user_id = $1 AND status = $2
                    ORDER BY created_at DESC
                    LIMIT $3 OFFSET $4
                    """,
                    user_id, status, limit, offset
                )
            else:
                rows = await conn.fetch(
                    """
                    SELECT agent_id, user_id, name, description, instructions, tools, status, created_at, updated_at
                    FROM agents
                    WHERE user_id = $1
                    ORDER BY created_at DESC
                    LIMIT $2 OFFSET $3
                    """,
                    user_id, limit, offset
                )
            
            return [AgentRepository._row_to_dict(row) for row in rows]
    
    @staticmethod
    async def count_agents_by_user(user_id: int, status: Optional[str] = None) -> int:
        """
        Count agents belonging to a user.
        
        Args:
            user_id: Owner user ID
            status: Optional status filter
            
        Returns:
            Count of matching agents
        """
        async with db.pool.acquire() as conn:
            if status and status != "all":
                result = await conn.fetchval(
                    "SELECT COUNT(*) FROM agents WHERE user_id = $1 AND status = $2",
                    user_id, status
                )
            else:
                result = await conn.fetchval(
                    "SELECT COUNT(*) FROM agents WHERE user_id = $1",
                    user_id
                )
            return result or 0
    
    @staticmethod
    async def update_agent_status(agent_id: str, status: str) -> Optional[Dict[str, Any]]:
        """
        Update an agent's status.
        
        Args:
            agent_id: UUID of the agent
            status: New status (pending, confirmed, rejected)
            
        Returns:
            Updated agent record, or None if not found
        """
        async with db.pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                UPDATE agents
                SET status = $2, updated_at = CURRENT_TIMESTAMP
                WHERE agent_id = $1
                RETURNING agent_id, user_id, name, description, instructions, tools, status, created_at, updated_at
                """,
                agent_id, status
            )
            
            if row:
                return AgentRepository._row_to_dict(row)
            return None
    
    @staticmethod
    async def delete_agent(agent_id: str, user_id: int) -> bool:
        """
        Delete an agent (ownership verified).
        
        Args:
            agent_id: UUID of the agent
            user_id: Owner user ID
            
        Returns:
            True if deleted, False if not found or not owned
        """
        async with db.pool.acquire() as conn:
            result = await conn.execute(
                "DELETE FROM agents WHERE agent_id = $1 AND user_id = $2",
                agent_id, user_id
            )
            return result == "DELETE 1"
    
    @staticmethod
    def _row_to_dict(row) -> Dict[str, Any]:
        """Convert asyncpg Row to dict with proper serialization."""
        tools = row["tools"]
        if isinstance(tools, str):
            tools = json.loads(tools)
        
        return {
            "agent_id": str(row["agent_id"]),
            "user_id": row["user_id"],
            "name": row["name"],
            "description": row["description"],
            "instructions": row["instructions"],
            "tools": tools if isinstance(tools, list) else list(tools),
            "status": row["status"],
            "created_at": row["created_at"].isoformat() if row["created_at"] else None,
            "updated_at": row["updated_at"].isoformat() if row["updated_at"] else None
        }
