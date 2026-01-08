"""
Supabase Admin Client - Service Role Access

This module provides admin-level database access using the service role key.
Use ONLY for operations that need to bypass RLS, such as:
- Audit logging (engine_runs)
- System-level operations

SECURITY: Never expose service role key to frontend.
"""
from supabase import create_client, Client
from config import settings
from typing import Dict, Any, Optional
from datetime import datetime, timezone
import uuid
import logging

logger = logging.getLogger(__name__)

# Singleton admin client
_admin_client: Optional[Client] = None


def get_admin_client() -> Client:
    """
    Get Supabase client with service role key.
    Bypasses RLS - use for admin operations only.
    """
    global _admin_client
    
    if _admin_client is None:
        if not settings.SUPABASE_URL or not settings.SUPABASE_SERVICE_ROLE_KEY:
            raise ValueError(
                "Supabase admin configuration missing. "
                "Check NEXT_PUBLIC_SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY"
            )
        
        _admin_client = create_client(
            settings.SUPABASE_URL,
            settings.SUPABASE_SERVICE_ROLE_KEY
        )
        logger.info("Initialized Supabase admin client (service role)")
    
    return _admin_client


def log_engine_run(
    case_id: str,
    engine: str,
    input_data: Dict[str, Any],
    output_data: Dict[str, Any],
    ranking_trace: Dict[str, Any],
    artifact_id: Optional[str] = None
) -> str:
    """
    Log an engine run to the engine_runs table.
    
    Uses service role to bypass RLS (no INSERT policy for regular users).
    
    Args:
        case_id: The case this engine run belongs to
        engine: Engine type ('initial_tp' or 'suggest_next')
        input_data: Input parameters as JSON
        output_data: Output results as JSON
        ranking_trace: Full ranking trace as JSON
        artifact_id: Optional artifact ID
    
    Returns:
        The generated run ID
    """
    client = get_admin_client()
    run_id = str(uuid.uuid4())
    
    record = {
        "id": run_id,
        "case_id": case_id,
        "artifact_id": artifact_id,
        "engine": engine,
        "input": input_data,
        "output": output_data,
        "ranking_trace": ranking_trace,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    
    try:
        result = client.table("engine_runs").insert(record).execute()
        
        if result.data:
            logger.info(f"Logged engine run: id={run_id}, engine={engine}, case={case_id}")
            return run_id
        else:
            logger.error(f"Failed to log engine run: no data returned")
            return run_id
            
    except Exception as e:
        logger.error(f"Failed to log engine run: {str(e)}")
        # Don't fail the main operation if audit logging fails
        return run_id


def get_engine_runs(
    case_id: Optional[str] = None,
    engine: Optional[str] = None,
    limit: int = 20
) -> list:
    """
    Retrieve engine runs (admin access).
    
    Args:
        case_id: Filter by case ID
        engine: Filter by engine type
        limit: Maximum records to return
    
    Returns:
        List of engine run records
    """
    client = get_admin_client()
    
    query = client.table("engine_runs").select("*")
    
    if case_id:
        query = query.eq("case_id", case_id)
    
    if engine:
        query = query.eq("engine", engine)
    
    result = query.order("created_at", desc=True).limit(limit).execute()
    
    return result.data or []
