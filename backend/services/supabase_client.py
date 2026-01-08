"""
Supabase client management
Provides both service role (admin) and anon (user-scoped) clients
"""
from supabase import create_client, Client
from config import settings
from typing import Optional
import logging

logger = logging.getLogger(__name__)


def get_admin_client() -> Client:
    """
    Get Supabase client with service role key.
    Bypasses RLS - use only for admin operations.
    """
    if not settings.SUPABASE_URL or not settings.SUPABASE_SERVICE_ROLE_KEY:
        raise ValueError("Supabase configuration missing. Check NEXT_PUBLIC_SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY")
    
    return create_client(
        settings.SUPABASE_URL,
        settings.SUPABASE_SERVICE_ROLE_KEY
    )


def get_anon_client() -> Client:
    """
    Get Supabase client with anon key.
    Respects RLS policies.
    """
    if not settings.SUPABASE_URL or not settings.SUPABASE_ANON_KEY:
        raise ValueError("Supabase configuration missing. Check NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_ANON_KEY")
    
    return create_client(
        settings.SUPABASE_URL,
        settings.SUPABASE_ANON_KEY
    )


def get_user_client(access_token: str) -> Client:
    """
    Get Supabase client authenticated as a specific user.
    Uses the user's access token for RLS-scoped operations.
    """
    client = get_anon_client()
    client.auth.set_session(access_token, "")
    return client
