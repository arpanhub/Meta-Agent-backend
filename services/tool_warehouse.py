"""
Tool Warehouse Client Service.
HTTP client for communicating with Tool Warehouse API.
"""

import httpx
from typing import Dict, Any, Optional

try:
    from core.config import settings
    from core.exceptions import ToolWarehouseError
except ImportError:
    from ..core.config import settings
    from ..core.exceptions import ToolWarehouseError


class ToolWarehouseClient:
    """
    HTTP client for Tool Warehouse API.
    Handles all communication with the Tool Warehouse service.
    """
    
    def __init__(self, base_url: str = None):
        self.base_url = base_url or settings.TOOL_WAREHOUSE_URL
    
    async def health_check(self) -> bool:
        """
        Check if Tool Warehouse is healthy.
        
        Returns:
            True if healthy, False otherwise
        """
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(f"{self.base_url}/health", timeout=5.0)
                return response.status_code == 200
        except Exception:
            return False
    
    async def get_tools(self) -> Dict[str, Any]:
        """
        Fetch tool registry from Tool Warehouse.
        
        Returns:
            Registry dictionary with all tools
            
        Raises:
            ToolWarehouseError: If request fails
        """
        print(f"[SERVICE:WAREHOUSE] get_tools: fetching from {self.base_url}")
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(f"{self.base_url}/tools", timeout=10.0)
                
                if response.status_code == 200:
                    return response.json()
                else:
                    raise ToolWarehouseError(
                        f"Failed to fetch tools: {response.text}",
                        status_code=response.status_code
                    )
        except httpx.TimeoutException:
            raise ToolWarehouseError("Tool Warehouse timeout - service may be unavailable")
        except httpx.RequestError as e:
            raise ToolWarehouseError(f"Cannot reach Tool Warehouse at {self.base_url}: {str(e)}")
    
    async def get_tool_code(self, tool_name: str) -> str:
        """
        Fetch tool source code from Tool Warehouse.
        
        Args:
            tool_name: Name of the tool
            
        Returns:
            Tool source code as string
            
        Raises:
            ToolWarehouseError: If request fails
        """
        print(f"[SERVICE:WAREHOUSE] get_tool_code: tool_name={tool_name}")
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"{self.base_url}/tools/{tool_name}/code",
                    timeout=10.0
                )
                
                if response.status_code == 200:
                    return response.text
                else:
                    raise ToolWarehouseError(
                        f"Failed to fetch tool code: {response.text}",
                        status_code=response.status_code
                    )
        except httpx.TimeoutException:
            raise ToolWarehouseError("Tool Warehouse timeout")
        except httpx.RequestError as e:
            raise ToolWarehouseError(f"Cannot reach Tool Warehouse: {str(e)}")
    
    async def execute_tool(
        self,
        tool_name: str,
        parameters: Dict[str, Any],
        user_credentials: Dict[str, str]
    ) -> Dict[str, Any]:
        """
        Execute a tool on Tool Warehouse with injected credentials.
        
        Args:
            tool_name: Name of the tool to execute
            parameters: Tool parameters
            user_credentials: Credentials to inject
            
        Returns:
            Execution response from Tool Warehouse
            
        Raises:
            ToolWarehouseError: If request fails
        """
        print(f"[SERVICE:WAREHOUSE] execute_tool: tool_name={tool_name}, params={list(parameters.keys())}")
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.base_url}/execute/{tool_name}",
                    json={
                        "parameters": parameters,
                        "user_credentials": user_credentials
                    },
                    timeout=30.0
                )
                
                if response.status_code == 200:
                    print(f"[SERVICE:WAREHOUSE] execute_tool: SUCCESS")
                    return response.json()
                else:
                    error_detail = response.json().get("detail", response.text)
                    print(f"[SERVICE:WAREHOUSE] execute_tool: ERROR - {error_detail}")
                    raise ToolWarehouseError(
                        f"Execution failed: {error_detail}",
                        status_code=response.status_code
                    )
        except httpx.TimeoutException:
            raise ToolWarehouseError("Tool execution timeout - tool may be taking too long")
        except httpx.RequestError as e:
            raise ToolWarehouseError(f"Cannot reach Tool Warehouse: {str(e)}")


# Singleton instance
warehouse_client = ToolWarehouseClient()
