"""
Security utilities for Meta-Layer.
Handles encryption/decryption of sensitive credentials.
"""

import os
import base64
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.backends import default_backend

# Import settings for configuration
try:
    from .config import settings
except ImportError:
    from core.config import settings


def get_encryption_key() -> bytes:
    """
    Derives encryption key from master password using PBKDF2.
    
    In production, consider using:
    - AWS KMS
    - Azure Key Vault
    - HashiCorp Vault
    
    Returns:
        bytes: URL-safe base64 encoded encryption key
    """
    master_password = settings.MASTER_ENCRYPTION_KEY
    salt = settings.ENCRYPTION_SALT.encode()
    
    if master_password == "dev-master-key-change-in-production":
        print("[SECURITY] WARNING: Using default dev encryption key - change in production!")
    
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=100000,
        backend=default_backend()
    )
    
    key = base64.urlsafe_b64encode(kdf.derive(master_password.encode()))
    return key


# Initialize Fernet cipher (lazy loading)
_cipher = None


def _get_cipher() -> Fernet:
    """Get or create the Fernet cipher instance."""
    global _cipher
    if _cipher is None:
        _cipher = Fernet(get_encryption_key())
    return _cipher


def encrypt_value(plain_text: str) -> str:
    """
    Encrypt a plain text value.
    
    Args:
        plain_text: The value to encrypt
        
    Returns:
        str: Base64 encoded encrypted value
    """
    if not plain_text:
        return ""
    cipher = _get_cipher()
    return cipher.encrypt(plain_text.encode()).decode()


def decrypt_value(encrypted_text: str) -> str:
    """
    Decrypt an encrypted value.
    
    Args:
        encrypted_text: The encrypted value to decrypt
        
    Returns:
        str: Decrypted plain text value
    """
    if not encrypted_text:
        return ""
    cipher = _get_cipher()
    return cipher.decrypt(encrypted_text.encode()).decode()
