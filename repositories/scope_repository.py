"""
Scope Repository - Scope/permission operations.
"""

from typing import List

try:
    from core.database import db
except ImportError:
    from ..core.database import db


class ScopeRepository:
    """Repository for scope-related database operations."""
    
    @staticmethod
    async def check_user_can_use_tool(user_id: int, tool_name: str) -> bool:
        """
        Check if user has all required scopes for a tool.
        
        Args:
            user_id: User ID
            tool_name: Tool name
            
        Returns:
            True if user can use the tool
        """
        print(f"[REPO:SCOPE] check_user_can_use_tool: user_id={user_id}, tool_name={tool_name}")
        if not db.pool:
            raise Exception("Database not connected")
        
        async with db.pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT 1 FROM v_user_available_tools WHERE user_id = $1 AND tool_name = $2",
                user_id, tool_name
            )
            result = row is not None
            print(f"[REPO:SCOPE] check_user_can_use_tool: result={result}")
            return result
    
    @staticmethod
    async def get_missing_scopes_for_tool(user_id: int, tool_name: str) -> List[str]:
        """
        Get list of scopes user is missing for a tool.
        
        Args:
            user_id: User ID
            tool_name: Tool name
            
        Returns:
            List of missing scope names
        """
        print(f"[REPO:SCOPE] get_missing_scopes_for_tool: user_id={user_id}, tool_name={tool_name}")
        if not db.pool:
            raise Exception("Database not connected")
        
        async with db.pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT s.scope_name
                FROM tool_required_scopes trs
                JOIN scopes s ON trs.scope_id = s.id
                WHERE trs.tool_name = $1
                AND s.id NOT IN (SELECT scope_id FROM user_scopes WHERE user_id = $2)
                """,
                tool_name, user_id
            )
            result = [row['scope_name'] for row in rows]
            print(f"[REPO:SCOPE] get_missing_scopes_for_tool: missing_scopes={result}")
            return result
    
    @staticmethod
    async def grant_scope_to_user(user_id: int, scope_name: str, granted_by: str = "system"):
        """
        Grant a scope to a user.
        
        Args:
            user_id: User ID
            scope_name: Scope name to grant
            granted_by: Who granted the scope
            
        Raises:
            Exception: If scope not found
        """
        print(f"[REPO:SCOPE] grant_scope_to_user: user_id={user_id}, scope_name={scope_name}, granted_by={granted_by}")
        if not db.pool:
            raise Exception("Database not connected")
        
        async with db.pool.acquire() as conn:
            scope_row = await conn.fetchrow("SELECT id FROM scopes WHERE scope_name = $1", scope_name)
            if not scope_row:
                print(f"[REPO:SCOPE] ERROR: Scope '{scope_name}' not found in database")
                raise Exception(f"Scope '{scope_name}' not found")
            
            await conn.execute(
                """
                INSERT INTO user_scopes (user_id, scope_id, granted_by)
                VALUES ($1, $2, $3)
                ON CONFLICT (user_id, scope_id) DO NOTHING
                """,
                user_id, scope_row['id'], granted_by
            )
            print(f"[REPO:SCOPE] grant_scope_to_user: granted scope_id={scope_row['id']} to user_id={user_id}")
    
    @staticmethod
    async def get_user_scopes(user_id: int) -> List[str]:
        """
        Get all scopes for a user.
        
        Args:
            user_id: User ID
            
        Returns:
            List of scope names
        """
        print(f"[REPO:SCOPE] get_user_scopes: user_id={user_id}")
        if not db.pool:
            raise Exception("Database not connected")
        
        async with db.pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT scope_name FROM v_user_scopes WHERE user_id = $1",
                user_id
            )
            result = [row['scope_name'] for row in rows]
            print(f"[REPO:SCOPE] get_user_scopes: found {len(result)} scopes: {result}")
            return result
