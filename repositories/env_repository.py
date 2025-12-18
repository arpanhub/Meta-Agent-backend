"""
Environment Repository - Environment variable operations.
"""

from typing import List, Dict, Optional

try:
    from core.database import db
    from core.security import encrypt_value, decrypt_value
except ImportError:
    from ..core.database import db
    from ..core.security import encrypt_value, decrypt_value


class EnvRepository:
    """Repository for environment variable database operations."""
    
    @staticmethod
    async def get_or_create_env_def(key: str, provider: str = None, level: str = "user") -> int:
        """
        Get or create an environment definition.
        
        Args:
            key: Environment variable key
            provider: Optional provider name
            level: Environment level (user, system, both)
            
        Returns:
            Environment definition ID
        """
        if not db.pool:
            raise Exception("Database not connected")
        
        async with db.pool.acquire() as conn:
            row = await conn.fetchrow("SELECT id FROM env_definitions WHERE key = $1", key)
            if row:
                return row['id']
            row = await conn.fetchrow(
                "INSERT INTO env_definitions (key, provider, level) VALUES ($1, $2, $3) RETURNING id",
                key, provider, level
            )
            return row['id']
    
    @staticmethod
    async def save_user_env(user_id: int, env_key: str, env_value: str, provider: str = None):
        """
        Save an encrypted environment variable for a user.
        
        Args:
            user_id: User ID
            env_key: Environment variable key
            env_value: Plain text value (will be encrypted)
            provider: Optional provider name
        """
        print(f"[REPO:ENV] save_user_env: user_id={user_id}, env_key={env_key}, provider={provider}")
        if not db.pool:
            raise Exception("Database not connected")
        
        env_def_id = await EnvRepository.get_or_create_env_def(env_key, provider, "user")
        encrypted = encrypt_value(env_value)
        
        async with db.pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO user_env_values (user_id, env_def_id, encrypted_value)
                VALUES ($1, $2, $3)
                ON CONFLICT (user_id, env_def_id)
                DO UPDATE SET encrypted_value = $3, updated_at = CURRENT_TIMESTAMP
                """,
                user_id, env_def_id, encrypted
            )
        print(f"[REPO:ENV] save_user_env: saved encrypted value for {env_key}")
    
    @staticmethod
    async def save_system_env(env_key: str, env_value: str, provider: str = None):
        """
        Save an encrypted system-level environment variable.
        
        Args:
            env_key: Environment variable key
            env_value: Plain text value (will be encrypted)
            provider: Optional provider name
        """
        if not db.pool:
            raise Exception("Database not connected")
        
        env_def_id = await EnvRepository.get_or_create_env_def(env_key, provider, "system")
        encrypted = encrypt_value(env_value)
        
        async with db.pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO system_env_values (env_def_id, encrypted_value)
                VALUES ($1, $2)
                ON CONFLICT (env_def_id)
                DO UPDATE SET encrypted_value = $2, updated_at = CURRENT_TIMESTAMP
                """,
                env_def_id, encrypted
            )
    
    
    async def fetch_envs(user_id: int, env_keys: List[str]) -> Dict[str, str]:
        """
        Fetch and decrypt environment variables for a user.
        Uses view with user -> system fallback.
        
        Args:
            user_id: User ID
            env_keys: List of env keys to fetch
            
        Returns:
            Dictionary of env_key -> decrypted_value
        """
        print(f"[REPO:ENV] fetch_envs: user_id={user_id}, env_keys={env_keys}")
        if not db.pool:
            raise Exception("Database not connected")
        
        async with db.pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT env_key, encrypted_value, value_source
                FROM v_user_effective_envs
                WHERE user_id = $1 AND env_key = ANY($2)
                """,
                user_id, env_keys
            )
            
            result = {}
            result = {}
            for row in rows:
                try:
                    # [SECURITY UPDATE] Return ENCRYPTED value directly.
                    # Decryption now happens at the Tool Warehouse side.
                    result[row['env_key']] = row['encrypted_value']
                    print(f"[REPO:ENV] fetch_envs: fetched encrypted {row['env_key']} from {row['value_source']}")
                except Exception as e:
                    print(f"[REPO:ENV] ERROR: Failed to process {row['env_key']}: {e}")
            
            print(f"[REPO:ENV] fetch_envs: returning {len(result)} encrypted credentials")
            return result
    
    @staticmethod
    async def check_missing_envs(user_id: int, required_envs: List[str]) -> List[str]:
        """
        Check which required envs are missing for a user.
        
        Args:
            user_id: User ID
            required_envs: List of required env keys
            
        Returns:
            List of missing env keys
        """
        if not db.pool:
            raise Exception("Database not connected")
        
        async with db.pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT env_key FROM v_user_effective_envs WHERE user_id = $1 AND env_key = ANY($2)",
                user_id, required_envs
            )
            existing = {row['env_key'] for row in rows}
            return [k for k in required_envs if k not in existing]
    
    @staticmethod
    async def check_missing_envs_for_tool(user_id: int, tool_name: str) -> List[str]:
        """
        Check which required envs for a tool are missing.
        
        Args:
            user_id: User ID
            tool_name: Tool name
            
        Returns:
            List of missing env keys
        """
        if not db.pool:
            raise Exception("Database not connected")
        
        async with db.pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT e.key AS env_key
                FROM tool_required_envs tre
                JOIN env_definitions e ON tre.env_def_id = e.id
                WHERE tre.tool_name = $1 AND tre.is_required = TRUE
                AND e.key NOT IN (
                    SELECT env_key FROM v_user_effective_envs WHERE user_id = $2
                )
                """,
                tool_name, user_id
            )
            return [row['env_key'] for row in rows]
    
    @staticmethod
    async def list_user_envs(user_id: int) -> List[Dict]:
        """
        List all env keys available to a user.
        
        Args:
            user_id: User ID
            
        Returns:
            List of dicts with key and source
        """
        if not db.pool:
            raise Exception("Database not connected")
        
        async with db.pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT env_key, value_source FROM v_user_effective_envs WHERE user_id = $1 ORDER BY env_key",
                user_id
            )
            return [{"key": row['env_key'], "source": row['value_source']} for row in rows]
