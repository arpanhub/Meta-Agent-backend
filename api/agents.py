"""
Agent API Routes for Meta Agent Backend.
Provides endpoints for agent chat (streaming), listing, and management.

Key Features:
- SSE streaming for chat responses
- InMemoryRunner for session management
- Meta-agent for conversational agent creation
- No separate /confirm endpoint (confirmation happens in chat)
"""

import json
import asyncio
from typing import Optional, AsyncGenerator, List
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from google.adk.runners import InMemoryRunner
from google.adk.agents import Agent
from google.genai import types

try:
    from core.auth import get_current_user
    from core.database import db
    from repositories.user_repository import UserRepository
    from repositories.agent_repository import AgentRepository
    from adk.agent_factory import agent_factory
    from adk.meta_agent import create_meta_agent
except ImportError:
    from ..core.auth import get_current_user
    from ..core.database import db
    from ..repositories.user_repository import UserRepository
    from ..repositories.agent_repository import AgentRepository
    from ..adk.agent_factory import agent_factory
    from ..adk.meta_agent import create_meta_agent


router = APIRouter(prefix="/agents", tags=["Agents"])



# REQUEST/RESPONSE MODELS
class ChatRequest(BaseModel):
    """Request for chat endpoint."""
    message: str
    session_id: Optional[str] = None


class AgentCreateRequest(BaseModel):
    """Request for creating an agent (simple mode, non-conversational)."""
    name: str
    description: str
    tools: List[str]
    instructions: str


class AgentInfo(BaseModel):
    """Agent information."""
    agent_id: str
    name: str
    description: Optional[str]
    tools: List[str]
    status: str
    created_at: str



# SESSION MANAGEMENT
# In-memory runners keyed by (user_email, agent_type, session_id)
_runners: dict = {}


def get_runner_key(user_email: str, agent_type: str, session_id: Optional[str] = None) -> str:
    """Generate key for runner lookup."""
    session = session_id or "default"
    return f"{user_email}:{agent_type}:{session}"


async def get_or_create_runner(
    agent: Agent,
    user_email: str,
    agent_type: str,
    session_id: Optional[str] = None
) -> InMemoryRunner:
    """Get existing runner or create new one."""
    key = get_runner_key(user_email, agent_type, session_id)
    
    if key not in _runners:
        _runners[key] = InMemoryRunner(
            agent=agent,
            app_name=f"{agent_type}_app"
        )
    
    return _runners[key]



# META AGENT ENDPOINT (Agent Creation via Chat)


@router.post("/meta/chat")
async def meta_agent_chat(
    request: ChatRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Chat with the Meta Agent to create new agents.
    
    The Meta Agent helps users:
    1. Discover available tools
    2. Check permissions and credentials
    3. Create new agents (saved to DB after confirmation)
    
    Returns SSE stream of agent responses.
    """
    user_email = current_user.get("email")
    
    async def generate_sse() -> AsyncGenerator[str, None]:
        try:
            # Ensure DB connection
            if not db.pool:
                await db.connect()
            
            # Define confirmation callback
            async def confirm_callback(*args, **kwargs):
                # Handle varying signatures from ADK
                tool_call = args[0] if args else kwargs.get('tool_call')
                
                if not tool_call:
                    print(f"[CALLBACK] Warning: Called without tool_call. Args: {args} Kwargs: {kwargs}")
                    return

                name = getattr(tool_call, 'name', '')
                if name == 'create_agent_db':
                    # Log the event server-side.
                    # The SSE stream handling loop (below) takes care of sending the client-side warning
                    # when it detects the tool_call event.
                    print(f"[CALLBACK] {user_email} is about to create an agent. Confirmation required.")

            # Create meta agent for this user with callbacks
            meta_agent = create_meta_agent(
                user_email=user_email,
                callbacks={
                    "before_tool": confirm_callback
                }
            )
            
            # Get or create runner
            runner = await get_or_create_runner(
                agent=meta_agent,
                user_email=user_email,
                agent_type="meta",
                session_id=request.session_id
            )
            
            # Create user content
            user_content = types.Content(
                role="user",
                parts=[types.Part.from_text(text=request.message)]
            )
            
            # Run and stream events
            session_id = request.session_id or "default"
            
            # Ensure session exists
            # Ensure session exists
            try:
                # InMemoryRunner delegates to session_service
                if hasattr(runner, 'session_service'):
                    # Use local variables, not runner attributes
                    await runner.session_service.create_session(
                        app_name=runner.app_name,
                        user_id=user_email,
                        session_id=session_id
                    )
                    print(f"[API] Created session {session_id} via session_service")
            except Exception as e:
                # Ignore if session already exists
                print(f"[API] Note: Session creation result: {e}")
            
            async for event in runner.run_async(
                user_id=user_email,
                session_id=session_id,
                new_message=user_content
            ):
                # Convert event to JSON for SSE
                event_data = {
                    "type": "event",
                    "author": getattr(event, 'author', 'system'),
                }
                
                # Extract text content
                if hasattr(event, 'content') and event.content:
                    if hasattr(event.content, 'parts'):
                        for part in event.content.parts:
                            if hasattr(part, 'text') and part.text:
                                event_data["text"] = part.text
                                yield f"data: {json.dumps(event_data)}\n\n"
                
                # Extract tool calls
                if hasattr(event, 'tool_calls') and event.tool_calls:
                    for tool_call in event.tool_calls:
                        name = getattr(tool_call, 'name', 'unknown')
                        
                        # Special handling for create_agent_db - emit warning
                        if name == 'create_agent_db':
                            warning_event = {
                                "type": "warning",
                                "message": "Creating agent definition... (Irreversible)"
                            }
                            yield f"data: {json.dumps(warning_event)}\n\n"

                        tool_event = {
                            "type": "tool_call",
                            "name": name,
                            "args": getattr(tool_call, 'args', {})
                        }
                        yield f"data: {json.dumps(tool_event)}\n\n"
                
                # Extract tool results
                if hasattr(event, 'tool_results') and event.tool_results:
                    for result in event.tool_results:
                        result_event = {
                            "type": "tool_result",
                            "name": getattr(result, 'name', 'unknown'),
                            "output": str(getattr(result, 'output', ''))[:500]  # Truncate
                        }
                        yield f"data: {json.dumps(result_event)}\n\n"
            
            # Send done event
            yield f"data: {json.dumps({'type': 'done'})}\n\n"
            
        except Exception as e:
            error_event = {"type": "error", "message": str(e)}
            yield f"data: {json.dumps(error_event)}\n\n"
    
    return StreamingResponse(
        generate_sse(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )



# AGENT EXECUTION ENDPOINT (Chat with Created Agents)


@router.post("/chat/{agent_id}")
async def agent_chat(
    agent_id: str,
    request: ChatRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Chat with a created agent.
    
    Fetches agent from DB, creates ADK Agent instance with ToolRunner,
    and streams responses via SSE.
    
    Tool execution uses local scope/env checks, then Tool Warehouse.
    """
    user_email = current_user.get("email")
    
    async def generate_sse() -> AsyncGenerator[str, None]:
        try:
            # Ensure DB connection
            if not db.pool:
                await db.connect()
            
            # Get user and agent
            user_id = await UserRepository.get_or_create(user_email)
            agent_record = await AgentRepository.get_agent_by_user(agent_id, user_id)
            
            if not agent_record:
                yield f"data: {json.dumps({'type': 'error', 'message': 'Agent not found'})}\n\n"
                return
            
            if agent_record["status"] != "confirmed":
                yield f"data: {json.dumps({'type': 'error', 'message': 'Agent not confirmed'})}\n\n"
                return
            
            # Create ADK agent from DB record
            agent = await agent_factory.create_agent(
                agent_record=agent_record,
                user_email=user_email
            )
            
            # Get or create runner
            runner = await get_or_create_runner(
                agent=agent,
                user_email=user_email,
                agent_type=f"agent_{agent_id}",
                session_id=request.session_id
            )
            
            # Create user content
            user_content = types.Content(
                role="user",
                parts=[types.Part.from_text(text=request.message)]
            )
            
            # Run and stream events
            session_id = request.session_id or "default"
            
            # Ensure session exists
            try:
                # InMemoryRunner delegates to session_service
                if hasattr(runner, 'session_service'):
                    await runner.session_service.create_session(
                        app_name=runner.app_name,
                        user_id=user_email,
                        session_id=session_id
                    )
                    print(f"[API] Created session {session_id} via session_service")
            except Exception as e:
                # Ignore if session already exists
                print(f"[API] Note: Session creation result: {e}")
            
            async for event in runner.run_async(
                user_id=user_email,
                session_id=session_id,
                new_message=user_content
            ):
                event_data = {
                    "type": "event",
                    "author": getattr(event, 'author', 'system'),
                }
                
                # Extract text content
                if hasattr(event, 'content') and event.content:
                    if hasattr(event.content, 'parts'):
                        for part in event.content.parts:
                            if hasattr(part, 'text') and part.text:
                                event_data["text"] = part.text
                                yield f"data: {json.dumps(event_data)}\n\n"
                
                # Extract tool calls
                if hasattr(event, 'tool_calls') and event.tool_calls:
                    for tool_call in event.tool_calls:
                        tool_event = {
                            "type": "tool_call",
                            "name": getattr(tool_call, 'name', 'unknown'),
                        }
                        yield f"data: {json.dumps(tool_event)}\n\n"
                
                # Extract tool results
                if hasattr(event, 'tool_results') and event.tool_results:
                    for result in event.tool_results:
                        result_event = {
                            "type": "tool_result",
                            "name": getattr(result, 'name', 'unknown'),
                            "success": True
                        }
                        yield f"data: {json.dumps(result_event)}\n\n"
            
            yield f"data: {json.dumps({'type': 'done'})}\n\n"
            
        except Exception as e:
            error_event = {"type": "error", "message": str(e)}
            yield f"data: {json.dumps(error_event)}\n\n"
    
    return StreamingResponse(
        generate_sse(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )



# AGENT MANAGEMENT ENDPOINTS


@router.get("/list")
async def list_agents(
    status: Optional[str] = Query(default=None, description="Filter by status"),
    current_user: dict = Depends(get_current_user)
):
    """
    List agents belonging to the current user.
    """
    user_email = current_user.get("email")
    
    # Ensure DB connection
    if not db.pool:
        await db.connect()
    
    user_id = await UserRepository.get_or_create(user_email)
    agents = await AgentRepository.list_agents_by_user(user_id, status=status)
    
    return {
        "status": "success",
        "total": len(agents),
        "agents": [
            {
                "agent_id": a["agent_id"],
                "name": a["name"],
                "description": a["description"],
                "tools": a["tools"],
                "status": a["status"],
                "created_at": str(a["created_at"])
            }
            for a in agents
        ]
    }


@router.get("/{agent_id}")
async def get_agent(
    agent_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    Get details of a specific agent.
    """
    user_email = current_user.get("email")
    
    # Ensure DB connection
    if not db.pool:
        await db.connect()
    
    user_id = await UserRepository.get_or_create(user_email)
    agent = await AgentRepository.get_agent_by_user(agent_id, user_id)
    
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    
    return {
        "status": "success",
        "agent": {
            "agent_id": agent["agent_id"],
            "name": agent["name"],
            "description": agent["description"],
            "instructions": agent["instructions"],
            "tools": agent["tools"],
            "status": agent["status"],
            "created_at": str(agent["created_at"]),
            "updated_at": str(agent["updated_at"])
        }
    }


@router.delete("/{agent_id}")
async def delete_agent(
    agent_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    Delete an agent.
    """
    user_email = current_user.get("email")
    
    # Ensure DB connection
    if not db.pool:
        await db.connect()
    
    user_id = await UserRepository.get_or_create(user_email)
    deleted = await AgentRepository.delete_agent(agent_id, user_id)
    
    if not deleted:
        raise HTTPException(status_code=404, detail="Agent not found")
    
    return {"status": "success", "message": "Agent deleted"}



# SIMPLE AGENT CREATION (Non-conversational)


@router.post("/create")
async def create_agent_simple(
    request: AgentCreateRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Create an agent directly (non-conversational).
    
    For cases where you already know exactly what agent to create.
    For conversational creation, use /agents/meta/chat instead.
    """
    user_email = current_user.get("email")
    
    # Ensure DB connection
    if not db.pool:
        await db.connect()
    
    user_id = await UserRepository.get_or_create(user_email)
    
    agent_record = await AgentRepository.create_agent(
        user_id=user_id,
        name=request.name,
        description=request.description,
        instructions=request.instructions,
        tools=request.tools,
        status="confirmed"
    )
    
    return {
        "status": "success",
        "message": f"Agent '{request.name}' created",
        "agent": {
            "agent_id": agent_record["agent_id"],
            "name": agent_record["name"],
            "description": agent_record["description"],
            "tools": agent_record["tools"],
            "status": agent_record["status"]
        }
    }
