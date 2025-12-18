"""
Configuration settings for Meta Agent Backend.
Centralizes environment variables, paths, and application settings.
"""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Base directory for meta_agent_backend
META_AGENT_BACKEND_DIR = os.path.dirname(os.path.dirname(__file__))

# Alias for compatibility
META_LAYER_DIR = META_AGENT_BACKEND_DIR

# Load .env file BEFORE reading any environment variables
_env_path = Path(META_AGENT_BACKEND_DIR) / ".env"
if _env_path.exists():
    load_dotenv(_env_path)
    print(f"[CONFIG] Loaded .env from {_env_path}")
else:
    print(f"[CONFIG] WARNING: .env file not found at {_env_path}")

# Ensure directory is in sys.path for imports
if META_AGENT_BACKEND_DIR not in sys.path:
    sys.path.insert(0, META_AGENT_BACKEND_DIR)


class Settings:
    """Application settings and configuration."""
    
    # App metadata
    APP_NAME = "Propel Meta Agent Backend"
    APP_DESCRIPTION = "Runtime agent orchestration server - creates and executes agents via ADK"
    VERSION = "1.0.0"
    SERVICE_NAME = "meta-agent-backend"

    # JWT settings (from environment)
    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "ADKMetaLayerSecretKey-CHANGE-IN-PROD")
    JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
    JWT_EXPIRATION_DAYS: int = int(os.getenv("JWT_EXPIRATION_DAYS", "30"))
    
    # Server settings
    DEFAULT_PORT = int(os.getenv("META_AGENT_BACKEND_PORT", "8000"))
    
    # Database (shared with meta_layer)
    DATABASE_URL = os.getenv("DATABASE_URL")
    if not DATABASE_URL:
        print("[CONFIG] WARNING: DATABASE_URL not set, using local default")
        DATABASE_URL = "postgresql://postgres:postgres@localhost:5432/meta-envs"
    
    # Meta-Layer URL (for tool execution routing)
    META_LAYER_URL = os.getenv("META_LAYER_URL")
    if not META_LAYER_URL:
        print("[CONFIG] WARNING: META_LAYER_URL not set, using local default")
        META_LAYER_URL = "http://localhost:8002"
    
    # Tool Warehouse (for registry access)
    TOOL_WAREHOUSE_URL = os.getenv("TOOL_WAREHOUSE_URL")
    if not TOOL_WAREHOUSE_URL:
        print("[CONFIG] WARNING: TOOL_WAREHOUSE_URL not set, using local default")
        TOOL_WAREHOUSE_URL = "http://localhost:8001"

    
    # Security
    MASTER_ENCRYPTION_KEY = os.getenv(
        "MASTER_ENCRYPTION_KEY",
        "dev-master-key-change-in-production"
    )
    ENCRYPTION_SALT = os.getenv(
        "ENCRYPTION_SALT",
        "propel-meta-layer-salt"
    )
    
    # Feature flags
    DEBUG = os.getenv("DEBUG", "false").lower() == "true"
    
    @classmethod
    def get_endpoints(cls) -> dict:
        """Return available API endpoints."""
        return {
            "health": "/health",
            # Agent management endpoints
            "agents_chat": "/meta/chat",
            "agent_chat": "/agents/chat/{agent_id}",
            
            # Tool Discovery
            "tools": "/tools",
            
            # Admin
            "admin_sync": "/admin/sync-registry",
            "admin_stats": "/admin/stats"
        }


# Singleton settings instance
settings = Settings()
