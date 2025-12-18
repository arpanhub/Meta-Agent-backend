"""
Tool Repository - Tool registry sync operations.
"""

from typing import Dict, Any

try:
    from core.database import db
except ImportError:
    from ..core.database import db


class ToolRepository:
    """Repository for tool-related database operations."""
    
    @staticmethod
    async def sync_from_registry(registry: Dict[str, Any]):
        """
        Sync tools from registry to database.
        Creates/updates tools, scopes, and env definitions.
        
        Args:
            registry: Tool registry from Tool Warehouse
        """
        print("[REPO:TOOL] sync_from_registry: starting sync")
        if not db.pool:
            raise Exception("Database not connected")
        
        tools = registry.get("tools", {})
        
        async with db.pool.acquire() as conn:
            for tool_name, tool_data in tools.items():
                print(f"[REPO:TOOL] sync_from_registry: syncing {tool_name}")
                
                # Upsert tool
                await conn.execute(
                    """
                    INSERT INTO tools (name, description, category, file_path, class_name, method_name)
                    VALUES ($1, $2, $3, $4, $5, $6)
                    ON CONFLICT (name) DO UPDATE SET
                        description = $2, category = $3, file_path = $4,
                        class_name = $5, method_name = $6, updated_at = CURRENT_TIMESTAMP
                    """,
                    tool_name,
                    tool_data.get("description", ""),
                    tool_data.get("category", "general"),
                    tool_data.get("file", ""),
                    tool_data.get("class", ""),
                    tool_data.get("method", "")
                )
                
                # Sync required scopes
                for scope_name in tool_data.get("required_scopes", []):
                    scope_row = await conn.fetchrow(
                        """
                        INSERT INTO scopes (scope_name, provider) 
                        VALUES ($1, $2) 
                        ON CONFLICT (scope_name) DO UPDATE SET scope_name = $1 
                        RETURNING id
                        """,
                        scope_name, tool_data.get("category", "general")
                    )
                    await conn.execute(
                        """
                        INSERT INTO tool_required_scopes (tool_name, scope_id) 
                        VALUES ($1, $2) 
                        ON CONFLICT DO NOTHING
                        """,
                        tool_name, scope_row['id']
                    )
                
                # Sync required envs
                for env_key in tool_data.get("required_env", []):
                    env_row = await conn.fetchrow(
                        """
                        INSERT INTO env_definitions (key, provider, level) 
                        VALUES ($1, $2, 'both') 
                        ON CONFLICT (key) DO UPDATE SET key = $1 
                        RETURNING id
                        """,
                        env_key, tool_data.get("category", "general")
                    )
                    await conn.execute(
                        """
                        INSERT INTO tool_required_envs (tool_name, env_def_id) 
                        VALUES ($1, $2) 
                        ON CONFLICT DO NOTHING
                        """,
                        tool_name, env_row['id']
                    )
        
        print(f"[REPO:TOOL] sync_from_registry: synced {len(tools)} tools")
