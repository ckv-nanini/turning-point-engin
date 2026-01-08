"""
Authentication service for Turning Point Engine
Handles JWT validation and user management via Supabase Auth
"""
from fastapi import HTTPException, Depends, Header
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
from typing import Optional
import logging
from services.supabase_client import get_admin_client, get_anon_client
from config import settings

logger = logging.getLogger(__name__)
security = HTTPBearer(auto_error=False)


class AuthUser:
    """Authenticated user representation"""
    def __init__(self, user_id: str, email: str, metadata: dict = None):
        self.id = user_id
        self.email = email
        self.metadata = metadata or {}


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> AuthUser:
    """
    Validate JWT and return current user.
    Raises HTTPException if token is invalid or missing.
    """
    if not credentials:
        raise HTTPException(status_code=401, detail="Authorization header missing")
    
    token = credentials.credentials
    
    try:
        # Verify token with Supabase
        client = get_admin_client()
        user_response = client.auth.get_user(token)
        
        if not user_response or not user_response.user:
            raise HTTPException(status_code=401, detail="Invalid or expired token")
        
        user = user_response.user
        return AuthUser(
            user_id=user.id,
            email=user.email,
            metadata=user.user_metadata or {}
        )
    except Exception as e:
        logger.error(f"Authentication error: {str(e)}")
        raise HTTPException(status_code=401, detail="Invalid or expired token")


async def get_optional_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> Optional[AuthUser]:
    """
    Get current user if authenticated, otherwise return None.
    """
    if not credentials:
        return None
    
    try:
        return await get_current_user(credentials)
    except HTTPException:
        return None


async def signup_user(email: str, password: str) -> dict:
    """
    Register a new user with email and password.
    Returns user data and session.
    """
    try:
        client = get_anon_client()
        response = client.auth.sign_up({
            "email": email,
            "password": password
        })
        
        if response.user:
            return {
                "user": {
                    "id": response.user.id,
                    "email": response.user.email
                },
                "session": {
                    "access_token": response.session.access_token if response.session else None,
                    "refresh_token": response.session.refresh_token if response.session else None
                } if response.session else None
            }
        else:
            raise HTTPException(status_code=400, detail="Signup failed")
    except Exception as e:
        logger.error(f"Signup error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


async def signin_user(email: str, password: str) -> dict:
    """
    Sign in user with email and password.
    Returns session with tokens.
    """
    try:
        client = get_anon_client()
        response = client.auth.sign_in_with_password({
            "email": email,
            "password": password
        })
        
        if response.user and response.session:
            return {
                "user": {
                    "id": response.user.id,
                    "email": response.user.email
                },
                "session": {
                    "access_token": response.session.access_token,
                    "refresh_token": response.session.refresh_token,
                    "expires_at": response.session.expires_at
                }
            }
        else:
            raise HTTPException(status_code=401, detail="Invalid credentials")
    except Exception as e:
        logger.error(f"Signin error: {str(e)}")
        raise HTTPException(status_code=401, detail="Invalid credentials")


async def signout_user(access_token: str) -> bool:
    """
    Sign out user and invalidate session.
    """
    try:
        client = get_admin_client()
        client.auth.sign_out()
        return True
    except Exception as e:
        logger.error(f"Signout error: {str(e)}")
        return False
