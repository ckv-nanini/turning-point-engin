"""
Configuration management for Turning Point Engine
All environment variables are loaded from .env file
"""
import os
from pathlib import Path
from dotenv import load_dotenv
from pydantic import BaseModel
from typing import Optional

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')


class Settings(BaseModel):
    """Application settings loaded from environment variables"""
    
    # Supabase Configuration
    SUPABASE_URL: str = os.environ.get('NEXT_PUBLIC_SUPABASE_URL', '')
    SUPABASE_ANON_KEY: str = os.environ.get('NEXT_PUBLIC_SUPABASE_ANON_KEY', '')
    SUPABASE_SERVICE_ROLE_KEY: str = os.environ.get('SUPABASE_SERVICE_ROLE_KEY', '')
    
    # LLM Configuration (provider-agnostic)
    LLM_PROVIDER: str = os.environ.get('LLM_PROVIDER', 'openai')
    LLM_MODEL: str = os.environ.get('LLM_MODEL', 'gpt-4o')
    LLM_API_KEY: str = os.environ.get('LLM_API_KEY', '')
    
    # MongoDB fallback (keeping for compatibility)
    MONGO_URL: str = os.environ.get('MONGO_URL', '')
    DB_NAME: str = os.environ.get('DB_NAME', 'turning_point_engine')
    
    # CORS
    CORS_ORIGINS: str = os.environ.get('CORS_ORIGINS', '*')
    
    # Chunking Configuration
    CHUNK_SIZE_TOKENS: int = int(os.environ.get('CHUNK_SIZE_TOKENS', '1000'))
    CHUNK_OVERLAP_TOKENS: int = int(os.environ.get('CHUNK_OVERLAP_TOKENS', '175'))
    
    # Storage
    STORAGE_BUCKET: str = os.environ.get('STORAGE_BUCKET', 'artifacts')


settings = Settings()


def validate_config():
    """Validate required configuration on startup"""
    missing = []
    
    if not settings.SUPABASE_URL:
        missing.append('NEXT_PUBLIC_SUPABASE_URL')
    if not settings.SUPABASE_ANON_KEY:
        missing.append('NEXT_PUBLIC_SUPABASE_ANON_KEY')
    if not settings.SUPABASE_SERVICE_ROLE_KEY:
        missing.append('SUPABASE_SERVICE_ROLE_KEY')
    
    if missing:
        raise ValueError(f"Missing required environment variables: {', '.join(missing)}")
    
    return True
