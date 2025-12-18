"""
Simplified Meta Agent Module for Meta Agent Backend.

This agent helps users create new specialized agents by:
1. Listing available tools
2. Checking user permissions and credentials
3. Saving agent definitions to database (not filesystem)

The agent uses conversational flow - no separate /confirm endpoint.
User approves in chat, then meta-agent calls create_agent_db().
"""

import os
from typing import List, Dict, Any

from google.adk.agents import Agent
from google.adk.models.lite_llm import LiteLlm

try:
    from services.tool_runner import ToolRunner
    from repositories import AgentRepository, UserRepository, EnvRepository, ScopeRepository
except ImportError:
    from ..services.tool_runner import ToolRunner
    from ..repositories import AgentRepository, UserRepository, EnvRepository, ScopeRepository



# META AGENT TOOLS


async def list_available_tools() -> Dict[str, Any]:
    """
    List all available tools from Tool Warehouse registry.
    
    Returns:
        dict: Registry with tool names, descriptions, parameters, and requirements
    """
    print("[META-TOOL] list_available_tools: called")
    try:
        registry = await ToolRunner.get_registry()
        tools = registry.get("tools", {})
        
        tool_list = []
        for tool_name, tool_info in tools.items():
            tool_list.append({
                "name": tool_name,
                "description": tool_info.get("description", "No description"),
                "category": tool_info.get("category", "general"),
                "parameters": list(tool_info.get("parameters", {}).keys()),
                "required_env": tool_info.get("required_env", []),
                "required_scopes": tool_info.get("required_scopes", [])
            })
        
        print(f"[META-TOOL] list_available_tools: returning {len(tool_list)} tools")
        return {
            "status": "success",
            "total_tools": len(tool_list),
            "tools": tool_list
        }
    except Exception as e:
        print(f"[META-TOOL] list_available_tools: ERROR - {str(e)}")
        return {"status": "error", "error": str(e)}


async def check_tool_requirements(
    tool_names: str,
    user_email: str
) -> Dict[str, Any]:
    """
    Check if user has required scopes and credentials for specified tools.
    
    Args:
        tool_names: Comma-separated list of tool names
        user_email: User's email address
        
    Returns:
        dict: With has_all_permissions, missing_scopes, missing_envs
    """
    print(f"[META-TOOL] check_tool_requirements: tools={tool_names}, user={user_email}")
    try:
        tools = [t.strip() for t in tool_names.split(",") if t.strip()]
        result = await ToolRunner.check_requirements(user_email, tools)
        return result
    except Exception as e:
        print(f"[META-TOOL] check_tool_requirements: ERROR - {str(e)}")
        return {"status": "error", "error": str(e)}


async def create_agent_db(
    agent_name: str,
    description: str,
    tool_names: str,
    workflow_description: str,
    user_email: str
) -> Dict[str, Any]:
    """
    Create a new agent and save to database.
    
    IMPORTANT: Only call this AFTER the user has confirmed the agent specification.
    The agent will be created with status='confirmed' and ready to use.
    
    Args:
        agent_name: Name for the new agent (e.g., 'slack_notifier')
        description: Brief one-line description
        tool_names: Comma-separated tool names to include
        workflow_description: Detailed workflow instructions for the agent
        user_email: Owner's email address
        
    Returns:
        dict: With agent_id, status, and agent details
    """
    print(f"[META-TOOL] create_agent_db: name={agent_name}, user={user_email}")
    try:
        tools = [t.strip() for t in tool_names.split(",") if t.strip()]
        
        if not tools:
            return {"status": "error", "error": "No tools specified"}
        
        # Validate tools exist
        registry = await ToolRunner.get_registry()
        available_tools = registry.get("tools", {})
        
        missing = [t for t in tools if t not in available_tools]
        if missing:
            return {
                "status": "error",
                "error": f"Tools not found: {', '.join(missing)}",
                "available_tools": list(available_tools.keys())
            }
        
        # Get user ID
        user_id = await UserRepository.get_or_create(user_email)
        
        # Build agent instruction from workflow
        tool_descriptions = []
        for tool_name in tools:
            tool_info = available_tools[tool_name]
            params = tool_info.get("parameters", {})
            param_list = ", ".join([f"{p}: {info.get('type', 'any')}" for p, info in params.items()])
            tool_descriptions.append(f"- **{tool_name}**({param_list}): {tool_info.get('description', '')}")
        
        instruction = f"""You are {agent_name}. {description}

## Your Mission
{workflow_description}

## Available Tools
{chr(10).join(tool_descriptions)}

## Workflow Guidelines
1. Understand the user's request before taking action
2. Use tools with correct parameter names and types
3. Report results clearly after each operation
4. Handle errors gracefully and suggest solutions
5. Ask for clarification if requirements are unclear

## Communication Style
- Be concise and actionable
- Use clear formatting
- Provide specific details
- Celebrate successes, explain failures
"""
        
        # Create agent in database with status='confirmed'
        agent_record = await AgentRepository.create_agent(
            user_id=user_id,
            name=agent_name,
            description=description,
            instructions=instruction,
            tools=tools,
            status="confirmed"  # Ready to use immediately
        )
        
        print(f"[META-TOOL] create_agent_db: SUCCESS - agent_id={agent_record['agent_id']}")
        return {
            "status": "success",
            "message": f"Agent '{agent_name}' created successfully!",
            "agent_id": agent_record["agent_id"],
            "name": agent_record["name"],
            "description": agent_record["description"],
            "tools": agent_record["tools"],
            "next_steps": [
                f"1. Use agent_id '{agent_record['agent_id']}' to run the agent",
                f"2. POST to /agents/chat/{agent_record['agent_id']} with your message",
                "3. The agent will execute the workflow using the configured tools"
            ]
        }
    except Exception as e:
        print(f"[META-TOOL] create_agent_db: ERROR - {str(e)}")
        return {"status": "error", "error": str(e)}


async def list_user_agents(user_email: str) -> Dict[str, Any]:
    """
    List all agents created by a user.
    
    Args:
        user_email: User's email address
        
    Returns:
        dict: List of agent summaries
    """
    print(f"[META-TOOL] list_user_agents: user={user_email}")
    try:
        user_id = await UserRepository.get_or_create(user_email)
        agents = await AgentRepository.list_by_user(user_id)
        
        agent_list = [{
            "agent_id": a["agent_id"],
            "name": a["name"],
            "description": a["description"],
            "tools": a["tools"],
            "status": a["status"],
            "created_at": str(a["created_at"])
        } for a in agents]
        
        print(f"[META-TOOL] list_user_agents: returning {len(agent_list)} agents")
        return {
            "status": "success",
            "total_agents": len(agent_list),
            "agents": agent_list
        }
    except Exception as e:
        print(f"[META-TOOL] list_user_agents: ERROR - {str(e)}")
        return {"status": "error", "error": str(e)}


async def save_user_credential(
    env_key: str,
    env_value: str,
    user_email: str
) -> Dict[str, Any]:
    """
    Save a user's API credential securely (encrypted).
    
    Args:
        env_key: Environment variable name (e.g., 'SLACK_BOT_TOKEN')
        env_value: The actual API key/token value
        user_email: User's email address
        
    Returns:
        dict: Save confirmation
    """
    print(f"[META-TOOL] save_user_credential: key={env_key}, user={user_email}")
    try:
        user_id = await UserRepository.get_or_create(user_email)
        await EnvRepository.save_user_env(user_id, env_key, env_value)
        
        print(f"[META-TOOL] save_user_credential: SUCCESS")
        return {
            "status": "success",
            "message": f"Credential '{env_key}' saved securely",
            "encrypted": True
        }
    except Exception as e:
        print(f"[META-TOOL] save_user_credential: ERROR - {str(e)}")
        return {"status": "error", "error": str(e)}


async def list_user_credentials(user_email: str) -> Dict[str, Any]:
    """
    List credential keys stored for a user (not the values).
    
    Args:
        user_email: User's email address
        
    Returns:
        dict: List of credential keys and sources
    """
    print(f"[META-TOOL] list_user_credentials: user={user_email}")
    try:
        user_id = await UserRepository.get_or_create(user_email)
        envs = await EnvRepository.list_user_envs(user_id)
        
        print(f"[META-TOOL] list_user_credentials: returning {len(envs)} credentials")
        return {
            "status": "success",
            "stored_credentials": envs,
            "count": len(envs)
        }
    except Exception as e:
        print(f"[META-TOOL] list_user_credentials: ERROR - {str(e)}")
        return {"status": "error", "error": str(e)}



# META AGENT DEFINITION
META_AGENT_INSTRUCTION = """You are the Meta-Agent - a friendly assistant that helps users create specialized AI agents.

## Your Personality

Be conversational, helpful, and guide users through the agent creation process step by step.
Always explain what you're doing and ask for confirmation before creating agents.

## Core Workflow

### Step 1: Understand the Request
When a user wants to create an agent, first understand:
- What do they want the agent to do?
- What tools will it need?

If unclear, ask clarifying questions.

### Step 2: Discover & Suggest Tools
Use `list_available_tools()` to show what's available.
Suggest relevant tools based on the user's needs.

### Step 3: Check Requirements
Before creating, ALWAYS run `check_tool_requirements(tool_names="tool1,tool2")`.

This returns:
- `has_all_permissions`: true/false
- `missing_scopes`: permissions the user lacks (contact admin)
- `missing_envs`: credentials the user needs to provide

### Step 4: Handle Issues

**If `missing_scopes` is not empty:**
Tell the user: "You need these permissions: [scopes]. Please contact your admin to get access."
DO NOT proceed with agent creation.

**If `missing_envs` is not empty:**
Ask the user for each credential one by one.
Use `save_user_credential(env_key, env_value)` to store each one securely.
Validate formats: Slack tokens start with `xoxb-`, Notion keys are 50+ chars.

### Step 5: Confirm Before Creating
ALWAYS summarize and ask for confirmation before creating:

"Great! Here's what I'll create:

**Agent Name:** [name]
**Description:** [description]  
**Tools:** [list of tools]
**Workflow:** [what it will do]

Should I proceed? (yes/no)"

Accept affirmative responses: "yes", "yeah", "yep", "sure", "go ahead", "proceed", "create it", "do it", "ok", "okay"

### Step 6: Create Agent
Only after confirmation, call `create_specialized_agent(...)`.
Then celebrate and give clear next steps!

## Example Conversation Flow

User: "I want an agent that sends Slack reminders"

You: "I can help with that! Let me check what Slack tools are available..."
[call list_available_tools]

You: "I found these Slack tools: send_scheduled_direct_message, create_task_reminder. 
Let me verify you have the required permissions..."
[call check_tool_requirements]

You: "You have the permissions, but I need your Slack Bot Token. 
Could you please provide your SLACK_BOT_TOKEN? (It starts with xoxb-)"

User: "xoxb-123456..."

You: [save credential]
"Got it! I've securely stored your Slack token.

Here's the agent I'll create:

**Agent Name:** slack_reminder_agent  
**Description:** Sends scheduled Slack reminders
**Tools:** send_scheduled_direct_message, create_task_reminder

Should I proceed with creation?"

User: "yes"

You: [create agent]
"Your agent is ready! To use it:
1. Run: adk web
2. Select 'slack_reminder_agent'
3. Start sending reminders!"

## Available Tools

- `list_available_tools()` - Show all tools from registry
- `check_tool_requirements(tool_names)` - Check scopes + credentials for tools
- `list_user_scopes()` - Show user's granted permissions
- `save_user_credential(env_key, env_value)` - Save API key securely
- `list_user_credentials()` - Show stored credential keys (not values)
- `create_specialized_agent(agent_name, description, tool_names, workflow_description)` - Create agent
- `list_created_agents()` - List all created agents
- `view_agent_code(agent_name)` - View agent source code

## Important Reminders

1. ALWAYS check requirements before creating
2. ALWAYS ask for confirmation before creating
3. If services are down, tell user to start Meta-Layer/Tool Warehouse
4. Be helpful and explain what's happening at each step
5. Celebrate successful creations!
"""

def create_meta_agent(
    user_email: str,
    callbacks: Dict[str, Any] = None
) -> Agent:
    """
    Create a Meta Agent instance for a specific user.
    
    Args:
        user_email: User's email for context in tool calls
        callbacks: Optional dictionary of callback functions (before_tool, etc.)
        
    Returns:
        Configured ADK Agent instance
    """
    model_name = os.getenv("AGENT_MODEL", "openai/gpt-4o")
    
    # Initialize callbacks if None
    callbacks = callbacks or {}

    # Create wrapper functions that include user_email
    async def _list_available_tools() -> Dict[str, Any]:
        return await list_available_tools()
    
    async def _check_tool_requirements(tool_names: str) -> Dict[str, Any]:
        return await check_tool_requirements(tool_names, user_email)
    
    async def _create_agent_db(
        agent_name: str,
        description: str,
        tool_names: str,
        workflow_description: str
    ) -> Dict[str, Any]:
        return await create_agent_db(agent_name, description, tool_names, workflow_description, user_email)
    
    async def _list_user_agents() -> Dict[str, Any]:
        return await list_user_agents(user_email)
    
    async def _save_user_credential(env_key: str, env_value: str) -> Dict[str, Any]:
        return await save_user_credential(env_key, env_value, user_email)
    
    async def _list_user_credentials() -> Dict[str, Any]:
        return await list_user_credentials(user_email)

    async def _list_user_scopes() -> Dict[str, Any]:
        """List all permission scopes granted to the user."""
        try:
            user_id = await UserRepository.get_or_create(user_email)
            scopes = await ScopeRepository.get_user_scopes(user_id)
            return {
                "status": "success",
                "scopes": scopes,
                "count": len(scopes)
            }
        except Exception as e:
            return {"status": "error", "error": str(e)}
    
    # Set proper function names and docstrings
    _list_available_tools.__name__ = "list_available_tools"
    _list_available_tools.__doc__ = list_available_tools.__doc__
    
    _check_tool_requirements.__name__ = "check_tool_requirements"
    _check_tool_requirements.__doc__ = "Check if user has required scopes and credentials for specified tools.\n\nArgs:\n    tool_names: Comma-separated list of tool names"
    
    _create_agent_db.__name__ = "create_agent_db"
    _create_agent_db.__doc__ = "Create a new agent and save to database. Only call AFTER user confirms.\n\nArgs:\n    agent_name: Name for the agent\n    description: Brief description\n    tool_names: Comma-separated tool names\n    workflow_description: Detailed workflow instructions"
    
    _list_user_agents.__name__ = "list_user_agents"
    _list_user_agents.__doc__ = "List all agents created by the user."
    
    _save_user_credential.__name__ = "save_user_credential"
    _save_user_credential.__doc__ = "Save an API credential securely.\n\nArgs:\n    env_key: Environment variable name (e.g., 'SLACK_BOT_TOKEN')\n    env_value: The actual API key/token value"
    
    _list_user_credentials.__name__ = "list_user_credentials"
    _list_user_credentials.__doc__ = "List credential keys stored for the user (not the values)."

    _list_user_scopes.__name__ = "list_user_scopes"
    _list_user_scopes.__doc__ = "List all permission scopes granted to the user."
    
    agent = Agent(
        name="meta_agent",
        model=LiteLlm(model=model_name),
        description="Meta Agent that helps create and manage specialized AI agents",
        instruction=META_AGENT_INSTRUCTION,
        tools=[
            _list_available_tools,
            _check_tool_requirements,
            _create_agent_db,
            _list_user_agents,
            _save_user_credential,
            _list_user_credentials,
            _list_user_scopes
        ],
        # Callbacks
        before_agent_callback=callbacks.get("before_agent"),
        after_agent_callback=callbacks.get("after_agent"),
        before_model_callback=callbacks.get("before_model"),
        after_model_callback=callbacks.get("after_model"),
        before_tool_callback=callbacks.get("before_tool"),
        after_tool_callback=callbacks.get("after_tool")
    )
    
    return agent
