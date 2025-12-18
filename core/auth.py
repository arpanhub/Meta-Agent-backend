"""
JWT Authentication utilities for Meta-Layer.
Provides token creation, verification, and FastAPI dependencies.
"""

import os
import jwt
from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from core.config import settings

# JWT configuration from settings (which reads from environment)
JWT_SECRET_KEY = settings.JWT_SECRET_KEY
JWT_ALGORITHM = settings.JWT_ALGORITHM
JWT_EXPIRATION_DAYS = settings.JWT_EXPIRATION_DAYS

security = HTTPBearer()

# Test user configuration (from environment)
TEST_USER = {
    "user_id": int(os.getenv("TEST_USER_ID", "1")),
    "email": os.getenv("TEST_USER_EMAIL", "test_user@adk.dev"),
    "username": os.getenv("TEST_USER_NAME", "Test_User")
}

def create_token(user_id: int, email:str, username:str,expires_days:int = JWT_EXPIRATION_DAYS)-> str:
    """
    Creat a JWT token for a user

    Args:
        user_id: User's database ID
        email: User's email
        username: User's username
        expires_days: Token expiry in days
        
    Returns:
        Encoded JWT token string
    """
    expire = datetime.now(timezone.utc) + timedelta(days=expires_days)
    payload = {
        "sub":str(user_id),
        "user_id":user_id,
        "email":email,
        "username":username,
        "exp":expire,
        "iat":datetime.now(timezone.utc)
    }

    token = jwt.encode(payload,JWT_SECRET_KEY,algorithm=JWT_ALGORITHM)
    print("Token=> "+token)
    return token;

def verify_token(token:str)-> str:
    """
    Verify and decode a JWT token.
    
    Args:
        token: JWT token string
        
    Returns:
        Decoded token payload
        
    Raises:
        HTTPException: If token is invalid or expired
    """

    try:
        payload = jwt.decode(token,JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail=f"Token has expired")
    except jwt.InvalidTokenError as e:
        raise HTTPException(status_code=401,detail=f"Invalid token:{str(e)}")
    
def get_current_user(credentials:HTTPAuthorizationCredentials = Depends(security))->dict:
    """
    FastAPI dependency to extract and validate current user from JWT.
    
    Args:
        credentials: HTTP Bearer token from Authorization header
        
    Returns:
        User payload from token
    """
    token = credentials.credentials
    payload = verify_token(token)

    return {
        "user_id": payload.get("user_id"),
        "email":payload.get("email"),
        "username":payload.get("username")
    }


def validate_user_access(current_user: dict, request_email: str) -> None:
    """
    Validate that the authenticated user matches the requested user.
    
    Args:
        current_user: User dict from JWT token
        request_email: Email from request body/params
        
    Raises:
        HTTPException 403: If token user doesn't match request user
    """
    if current_user["email"].lower() != request_email.lower():
        raise HTTPException(
            status_code=403,
            detail=f"Access denied: Token user '{current_user['email']}' cannot access data for '{request_email}'"
        )


def generate_test_token() -> str:
    """
    Generate a test token for simulation purposes.
    Uses hardcoded TEST_USER credentials.
    
    Returns:
        JWT token string valid for 30 days
    """
    return create_token(
        user_id=TEST_USER["user_id"],
        email = TEST_USER["email"],
        username=TEST_USER["username"]
    )

if __name__ == "__main__":
    token = generate_test_token()
    print("=" * 60)
    print("TEST JWT TOKEN (Valid for 30 days)")
    print("=" * 60)
    print(token)
    print("=" * 60)
    print(f"User: {TEST_USER}")
    print("=" * 60)

