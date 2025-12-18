"""
Agent Manager Service
Handles dynamic mounting of agent endpoints.
"""

from fastapi import FastAPI
from ag_ui_adk import ADKAgent, add_adk_fastapi_endpoint
from adk.agent_factory import agent_factory
from repositories.agent_repository import AgentRepository
from repositories.user_repository import UserRepository
from core.database import db
import asyncio

# Cache of mounted agent IDs to avoid duplicates
_mounted_agents = set()

async def mount_agent_endpoint(app: FastAPI, agent_id: str, user_email: str):
    """
    Mount a single agent's AG-UI endpoint.
    Path: /copilotkit/{agent_id}
    """
    if agent_id in _mounted_agents:
        print(f"[AGENT-MANAGER] Agent {agent_id} already mounted.")
        return

    try:
        user_id = await UserRepository.get_or_create(user_email)
        agent_record = await AgentRepository.get_agent_by_user(agent_id, user_id)
        
        if not agent_record:
            print(f"[AGENT-MANAGER] Agent {agent_id} not found/accessible.")
            return

        # Create ADK Agent
        agent_instance = await agent_factory.create_agent(agent_record, user_email)
        adk_wrapper = ADKAgent(agent_instance)

        # Mount endpoint
        # add_adk_fastapi_endpoint attaches the route to the app
        add_adk_fastapi_endpoint(app, adk_wrapper, path=f"/copilotkit/{agent_id}")
        
        _mounted_agents.add(agent_id)
        print(f"[AGENT-MANAGER] Mounted agent {agent_id} at /copilotkit/{agent_id}")

    except Exception as e:
        print(f"[AGENT-MANAGER] Failed to mount agent {agent_id}: {e}")


async def mount_all_generated_agents(app: FastAPI):
    """
    Mount all confirmed agents found in the DB.
    Should be called at startup.
    """
    if not db.pool:
        await db.connect()
        
    try:
        # Fetch all confirmed agents
        # We need a query that returns agent_id and user_email (via user_id)
        # Assuming single user concept for now or fetching all.
        # For simplicity in this demo, we fetch ALL agents.
        query = """
        SELECT a.agent_id, u.email 
        FROM agents a
        JOIN users u ON a.user_id = u.id
        WHERE a.status = 'confirmed'
        """
        
        async with db.pool.acquire() as conn:
            rows = await conn.fetch(query)
        
        for row in rows:
            await mount_agent_endpoint(app, row["agent_id"], row["email"])
            
    except Exception as e:
        print(f"[AGENT-MANAGER] Error listing agents for mounting: {e}")

        
