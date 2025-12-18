"""
Custom exceptions for Meta-Layer.
Provides structured error handling across the application.
"""

from typing import Optional, List


class MetaLayerError(Exception):
    """Base exception for all Meta-Layer errors."""
    
    def __init__(self, message: str, error_code: str = "META_LAYER_ERROR"):
        self.message = message
        self.error_code = error_code
        super().__init__(self.message)


class DatabaseError(MetaLayerError):
    """Database connection or query errors."""
    
    def __init__(self, message: str):
        super().__init__(message, "DATABASE_ERROR")


class UserNotFoundError(MetaLayerError):
    """User not found in database."""
    
    def __init__(self, email: str):
        super().__init__(f"User not found: {email}", "USER_NOT_FOUND")
        self.email = email


class ToolNotFoundError(MetaLayerError):
    """Tool not found in registry."""
    
    def __init__(self, tool_name: str):
        super().__init__(f"Tool not found: {tool_name}", "TOOL_NOT_FOUND")
        self.tool_name = tool_name


class ScopeRequiredError(MetaLayerError):
    """User lacks required scopes for tool."""
    
    def __init__(self, tool_name: str, missing_scopes: List[str]):
        self.tool_name = tool_name
        self.missing_scopes = missing_scopes
        super().__init__(
            f"Missing required scopes for '{tool_name}': {', '.join(missing_scopes)}",
            "SCOPE_REQUIRED"
        )


class CredentialMissingError(MetaLayerError):
    """Required credentials not found for user."""
    
    def __init__(self, missing_credentials: List[str]):
        self.missing_credentials = missing_credentials
        super().__init__(
            f"Missing required credentials: {', '.join(missing_credentials)}",
            "CREDENTIAL_MISSING"
        )


class ToolExecutionError(MetaLayerError):
    """Error during tool execution."""
    
    def __init__(self, tool_name: str, message: str):
        self.tool_name = tool_name
        super().__init__(f"Tool '{tool_name}' execution failed: {message}", "EXECUTION_ERROR")


class ToolWarehouseError(MetaLayerError):
    """Error communicating with Tool Warehouse."""
    
    def __init__(self, message: str, status_code: Optional[int] = None):
        self.status_code = status_code
        super().__init__(f"Tool Warehouse error: {message}", "WAREHOUSE_ERROR")


class EncryptionError(MetaLayerError):
    """Error during encryption/decryption."""
    
    def __init__(self, message: str):
        super().__init__(f"Encryption error: {message}", "ENCRYPTION_ERROR")
