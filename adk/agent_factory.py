"""
ADK Agent Factory for Meta Agent Backend.
Dynamically creates Google ADK Agent instances from database records.

Uses ToolRunner for local scope/env checks, then executes via Tool Warehouse.
No HTTP calls to Meta-Layer - everything is local.
"""

import os
from typing import List, Dict, Any, Callable, Optional

from google.adk.agents import Agent
from google.adk.models.lite_llm import LiteLlm

try:
    from services.tool_runner import ToolRunner
except ImportError:
    from ..services.tool_runner import ToolRunner


class AgentFactory:
    """
    Factory for creating ADK Agent instances from database agent records.
    
    Generates tool functions that use ToolRunner for execution.
    ToolRunner handles scope checks, credential fetch, and Tool Warehouse calls.
    """
    
    def __init__(self):
        self.model_name = os.getenv("AGENT_MODEL", "openai/gpt-4o")
    
    async def create_agent(
        self,
        agent_record: Dict[str, Any],
        user_email: str,
        callbacks: Optional[Dict[str, Callable]] = None
    ) -> Agent:
        """
        Create an ADK Agent instance from a database agent record.
        
        Args:
            agent_record: Agent data from database (from AgentRepository)
            user_email: User email for tool execution context
            callbacks: Optional dict of ADK callbacks to register
            
        Returns:
            Configured google.adk.agents.Agent instance
        """
        # Generate tool functions using ToolRunner
        tool_functions = await self._generate_tool_functions(
            tool_names=agent_record["tools"],
            user_email=user_email
        )
        
        # Build the agent
        agent = Agent(
            name=agent_record["name"],
            model=LiteLlm(model=self.model_name),
            description=agent_record.get("description") or "",
            instruction=agent_record["instructions"],
            tools=tool_functions,
            # Callbacks
            before_agent_callback=callbacks.get("before_agent") if callbacks else None,
            after_agent_callback=callbacks.get("after_agent") if callbacks else None,
            before_model_callback=callbacks.get("before_model") if callbacks else None,
            after_model_callback=callbacks.get("after_model") if callbacks else None,
            before_tool_callback=callbacks.get("before_tool") if callbacks else None,
            after_tool_callback=callbacks.get("after_tool") if callbacks else None,
        )
        
        return agent
    
    async def _generate_tool_functions(
        self,
        tool_names: List[str],
        user_email: str
    ) -> List[Callable]:
        """
        Generate tool functions that use ToolRunner.
        
        Each function:
        1. Validates scope via local DB (ScopeRepository)
        2. Fetches credentials via local DB (EnvRepository)
        3. Executes on Tool Warehouse with just credentials
        
        Args:
            tool_names: List of tool names from the agent record
            user_email: User email for execution context
            
        Returns:
            List of callable tool functions
        """
        tool_functions = []
        
        # Get registry to build tool metadata
        registry = await ToolRunner.get_registry()
        tools = registry.get("tools", {})
        
        for tool_name in tool_names:
            tool_info = tools.get(tool_name, {})
            tool_fn = ToolRunner.create_tool_function(tool_name, tool_info, user_email)
            tool_functions.append(tool_fn)
        
        return tool_functions


# Singleton factory instance
agent_factory = AgentFactory()
