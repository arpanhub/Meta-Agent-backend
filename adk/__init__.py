"""
ADK integration package for Meta Agent Backend.
Provides factory and utilities for runtime agent creation.
"""

from .agent_factory import AgentFactory, agent_factory
from .meta_agent import create_meta_agent

__all__ = ["AgentFactory", "agent_factory", "create_meta_agent"]
