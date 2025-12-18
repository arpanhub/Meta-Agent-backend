"""
Core module for Meta-Layer.
Contains configuration, database, security, and exception handling.
"""

from .config import settings, Settings, META_LAYER_DIR
from .database import db, Database
from .security import encrypt_value, decrypt_value, get_encryption_key
from .exceptions import (
    MetaLayerError,
    DatabaseError,
    UserNotFoundError,
    ToolNotFoundError,
    ScopeRequiredError,
    CredentialMissingError,
    ToolExecutionError,
    ToolWarehouseError,
    EncryptionError,
)

__all__ = [
    # Configuration
    "settings",
    "Settings",
    "META_LAYER_DIR",
    # Database
    "db",
    "Database",
    # Security
    "encrypt_value",
    "decrypt_value",
    "get_encryption_key",
    # Exceptions
    "MetaLayerError",
    "DatabaseError",
    "UserNotFoundError",
    "ToolNotFoundError",
    "ScopeRequiredError",
    "CredentialMissingError",
    "ToolExecutionError",
    "ToolWarehouseError",
    "EncryptionError",
]
