"""
Meta Agent Backend Service
Runtime agent orchestration server - creates and executes agents via ADK.
"""

from contextlib import asynccontextmanager
import uvicorn
from fastapi import FastAPI

# Core Imports
try:
    from core import db, settings
    from routes import health_router, admin_router
    from routes.tools import router as tools_router
    from api import agents_router
except ImportError:
    import sys
    import os
    # Fallback to local import if running as script
    sys.path.append(os.path.dirname(os.path.abspath(__file__)))
    from core import db, settings
    from routes import health_router, admin_router
    from routes.tools import router as tools_router
    from api import agents_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage startup and shutdown lifecycle events."""
    # Startup
    await db.connect()
    print("[SERVER] Meta Agent Backend started - Database connected")
    
    # Mount Created Agents
    try:
        from services.agent_manager import mount_all_generated_agents
        await mount_all_generated_agents(app)
    except Exception as e:
        print(f"[SERVER] Failed to mount agents: {e}")
        
    yield
    # Shutdown
    await db.disconnect()
    print("[SERVER] Meta Agent Backend stopped - Database disconnected")


# Initialize FastAPI App
app = FastAPI(
    title="Propel Meta Agent Backend",
    version="1.0.0",
    description="Runtime agent orchestration server - creates and executes agents via Google ADK",
    lifespan=lifespan
)

# CORS Configuration
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins for dev; restrict to localhost:3000 in prod
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- ROUTERS ---

# 1. Agent API (Primary)
app.include_router(agents_router)

# 2. Meta-Layer / Management API
app.include_router(health_router)
app.include_router(admin_router)
app.include_router(tools_router)

# Admin Refresh Endpoint
@app.post("/admin/refresh-agents")
async def refresh_agents_endpoint():
    """Manually trigger mounting of new agents."""
    from services.agent_manager import mount_all_generated_agents
    await mount_all_generated_agents(app)
    return {"status": "success", "message": "Agents refreshed"}


# --- AG-UI / ADK INTEGRATION ---
# This block sets up the real-time agent connection for the frontend

try:
    from ag_ui_adk import ADKAgent, add_adk_fastapi_endpoint
    from adk.meta_agent import create_meta_agent
    
    # Create the Meta Agent instance (Singleton context)
    meta_agent_instance = create_meta_agent(
        user_email="test_user@adk.dev",
        callbacks={}
    )
    
    # Wrap with AG-UI ADK Protocol
    adk_agent = ADKAgent(meta_agent_instance)
    
    # Mount the AG-UI Endpoint
    # Frontend connects here: http://localhost:8000/copilotkit
    add_adk_fastapi_endpoint(app, adk_agent, path="/copilotkit")
    print("[AG-UI] Endpoint mounted successfully at /copilotkit")
    
except ImportError as e:
    print(f"[AG-UI] WARNING: Integration skipped. Missing dependency: {e}")
except Exception as e:
    print(f"[AG-UI] ERROR: Integration failed: {e}")


# --- ROOT ENDPOINT ---
@app.get("/")
async def root():
    """Root endpoint returning service identity."""
    return {
        "service": settings.APP_NAME,
        "version": settings.VERSION,
        "description": settings.APP_DESCRIPTION,
        "docs": "/docs"
    }


# --- ENTRY POINT ---

if __name__ == "__main__":
    # Ensure port 8000 for standard compatibility
    port = settings.DEFAULT_PORT or 8000
    uvicorn.run(app, host="0.0.0.0", port=port)