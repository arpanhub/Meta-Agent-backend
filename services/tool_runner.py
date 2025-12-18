"""
Tool Runner Service.
Executes tools with local scope/env checks, then calls Tool Warehouse.

This replaces the HTTP-to-Meta-Layer pattern with direct repository access.
"""

from typing import Dict, Any, Optional, List
import asyncio
import inspect
from inspect import Parameter

try:
    from repositories import UserRepository, EnvRepository, ScopeRepository
    from services.tool_warehouse import warehouse_client
    from core.exceptions import ScopeRequiredError, CredentialMissingError, ToolNotFoundError
except ImportError:
    from ..repositories import UserRepository, EnvRepository, ScopeRepository
    from ..services.tool_warehouse import warehouse_client
    from ..core.exceptions import ScopeRequiredError, CredentialMissingError, ToolNotFoundError


class ToolRunner:
    """
    Runs tools with scope/env validation using local DB access.
    
    Flow:
    1. Get/create user from email
    2. Check scopes via ScopeRepository
    3. Fetch credentials via EnvRepository (user → system fallback)
    4. Execute on Tool Warehouse with just credentials (no user context)
    """
    
    _registry_cache: Dict[str, Any] = {}
    _cache_lock = asyncio.Lock()
    
    @classmethod
    async def get_registry(cls) -> Dict[str, Any]:
        """Get tool registry from Tool Warehouse (cached)."""
        async with cls._cache_lock:
            if not cls._registry_cache:
                cls._registry_cache = await warehouse_client.get_tools()
            return cls._registry_cache
    
    @classmethod
    def clear_cache(cls):
        """Clear the registry cache."""
        cls._registry_cache = {}
    
    @classmethod
    async def list_tools(cls) -> Dict[str, Any]:
        """
        List all available tools from registry.
        
        Returns:
            Registry with all tools and their metadata
        """
        registry = await cls.get_registry()
        return registry
    
    @classmethod
    async def get_tool_info(cls, tool_name: str) -> Optional[Dict[str, Any]]:
        """
        Get info for a specific tool.
        
        Args:
            tool_name: Tool name
            
        Returns:
            Tool info dict or None if not found
        """
        registry = await cls.get_registry()
        tools = registry.get("tools", {})
        return tools.get(tool_name)


    @classmethod
    async def check_requirements(
        cls,
        user_email: str,
        tool_names: List[str]
    ) -> Dict[str, Any]:
        """
        Check if user has all required scopes and credentials for tools.
        
        Args:
            user_email: User's email
            tool_names: List of tool names to check
            
        Returns:
            Dict with has_all_permissions, missing_scopes, missing_envs
        """
        print(f"[RUNNER] check_requirements: user={user_email}, tools={tool_names}")
        
        # Get user
        user_id = await UserRepository.get_or_create(user_email)
        
        # Get registry
        registry = await cls.get_registry()
        tools = registry.get("tools", {})
        
        missing_scopes = set()
        missing_envs = set()
        required_scopes = set()
        required_envs = set()
        missing_tools = []
        
        for tool_name in tool_names:
            if tool_name not in tools:
                missing_tools.append(tool_name)
                continue
            
            tool_info = tools[tool_name]
            tool_scopes = tool_info.get("required_scopes", [])
            tool_envs = tool_info.get("required_env", [])
            
            required_scopes.update(tool_scopes)
            required_envs.update(tool_envs)
            
            # Check scopes
            can_use = await ScopeRepository.check_user_can_use_tool(user_id, tool_name)
            if not can_use:
                tool_missing = await ScopeRepository.get_missing_scopes_for_tool(user_id, tool_name)
                missing_scopes.update(tool_missing)
        
        # Check envs
        if required_envs:
            env_missing = await EnvRepository.check_missing_envs(user_id, list(required_envs))
            missing_envs.update(env_missing)
        
        result = {
            "user_email": user_email,
            "tools": tool_names,
            "missing_tools": missing_tools,
            "required_scopes": list(required_scopes),
            "required_envs": list(required_envs),
            "missing_scopes": list(missing_scopes),
            "missing_envs": list(missing_envs),
            "has_all_permissions": len(missing_scopes) == 0 and len(missing_envs) == 0 and len(missing_tools) == 0
        }
        
        print(f"[RUNNER] check_requirements: result={result}")
        return result
    
    
    @classmethod
    async def execute(
        cls,
        tool_name: str,
        parameters: Dict[str, Any],
        user_email: str
    ) -> Dict[str, Any]:
        """
        Execute a tool with scope/env validation.
        
        Args:
            tool_name: Name of the tool to execute
            parameters: Tool parameters
            user_email: User's email for scope/credential lookup
            
        Returns:
            Dict with success, result, error
        """
        print(f"[RUNNER] execute: tool={tool_name}, user={user_email}")
        
        try:
            # 1. Get user
            user_id = await UserRepository.get_or_create(user_email)
            print(f"[RUNNER] execute: user_id={user_id}")
            
            # 2. Check scopes
            can_use = await ScopeRepository.check_user_can_use_tool(user_id, tool_name)
            if not can_use:
                missing = await ScopeRepository.get_missing_scopes_for_tool(user_id, tool_name)
                print(f"[RUNNER] execute: DENIED - missing scopes: {missing}")
                return {
                    "success": False,
                    "tool_name": tool_name,
                    "error": f"Permission denied. Missing scopes: {', '.join(missing)}"
                }
            
            # 3. Get tool info from registry
            tool_info = await cls.get_tool_info(tool_name)
            if not tool_info:
                print(f"[RUNNER] execute: ERROR - tool not found")
                return {
                    "success": False,
                    "tool_name": tool_name,
                    "error": f"Tool '{tool_name}' not found in registry"
                }
            
            required_envs = tool_info.get("required_env", [])
            print(f"[RUNNER] execute: required_envs={required_envs}")
            
            # 4. Fetch credentials (user → system fallback)
            credentials = await EnvRepository.fetch_envs(user_id, required_envs)
            
            missing = [env for env in required_envs if env not in credentials]
            if missing:
                print(f"[RUNNER] execute: DENIED - missing credentials: {missing}")
                return {
                    "success": False,
                    "tool_name": tool_name,
                    "error": f"Missing required credentials: {', '.join(missing)}"
                }
            
            # 5. Execute on Tool Warehouse (just credentials, no user context)
            print(f"[RUNNER] execute: calling Tool Warehouse with {len(credentials)} credentials")
            result = await warehouse_client.execute_tool(
                tool_name=tool_name,
                parameters=parameters,
                user_credentials=credentials
            )
            
            print(f"[RUNNER] execute: SUCCESS")
            return result
        
        except Exception as e:
            print(f"[RUNNER] execute: ERROR - {str(e)}")
            return {
                "success": False,
                "tool_name": tool_name,
                "error": f"Execution error: {str(e)}"
            }
    
        
    # This function is a code Generator , its job is to dynamically create a 'fake' python function on the fly that matches a tool definition from our database.
    @classmethod
    def create_tool_function(cls, tool_name: str, tool_info: Dict[str, Any], user_email: str):
        """
        Create a callable function for an ADK agent tool.
        Dynamically builds signature, docstring, and annotations from registry info.
        """
        description = tool_info.get("description", "")
        parameters = tool_info.get("parameters", {})
        
        # Type mapping for converting string types to Python types
        type_mapping = {
            "str": str, "int": int, "bool": bool, 
            "list": list, "dict": dict, "float": float
        }

        async def tool_fn(**kwargs) -> Dict[str, Any]:
            """Dynamic tool function that executes via ToolRunner."""
            print(f"[TOOL:{tool_name}] called with: {list(kwargs.keys())}")
            result = await cls.execute(tool_name, kwargs, user_email)
            if result.get("success"):
                return result.get("result", result)
            else:
                raise Exception(result.get("error", "Tool execution failed"))
        
        # 1. Set Basic Metadata
        tool_fn.__name__ = tool_name
        
        # 2. Build Metadata (Docstring, Annotations, Signature) in one pass
        docstring_parts = [description, "\nArgs:"]
        annotations = {}
        sig_params = []
        
        for param_name, param_info in parameters.items():
            # Extract info
            p_type_str = param_info.get("type", "str")
            p_desc = param_info.get("description", "No description")
            p_default = param_info.get("default", Parameter.empty)
            p_required = param_info.get("required", False)
            
            # Resolve Python type
            python_type = type_mapping.get(p_type_str, str)
            
            # Update Annotations
            annotations[param_name] = python_type
            
            # Update Docstring
            docstring_parts.append(f"    {param_name} ({p_type_str}): {p_desc}")
            
            # Update Signature Parameter
            # If required, default is empty. If optional foundation, use default value.
            default_val = Parameter.empty if p_required else p_default
            
            sig_params.append(
                Parameter(
                    param_name,
                    kind=Parameter.POSITIONAL_OR_KEYWORD,
                    annotation=python_type,
                    default=default_val
                )
            )

        # 3. Apply Metadata
        tool_fn.__doc__ = "\n".join(docstring_parts)
        tool_fn.__annotations__ = annotations
        tool_fn.__signature__ = inspect.Signature(sig_params)
        
        return tool_fn
