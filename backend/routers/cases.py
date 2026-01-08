"""
Cases router
Manage reasoning contexts and case state
Phase 4B: Apply endpoint (permission-gated)
"""
from fastapi import APIRouter, HTTPException, Depends, Query
from typing import List
from datetime import datetime, timezone
import uuid
import logging

from models.schemas import (
    CaseCreate, CaseUpdate, CaseResponse, EventType,
    ApplyRequest, ApplyResponse, LinkCheckResponse
)
from services.auth import get_current_user, AuthUser
from services.supabase_client import get_admin_client

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/cases", tags=["Cases"])


@router.post("", response_model=CaseResponse)
async def create_case(
    data: CaseCreate,
    current_user: AuthUser = Depends(get_current_user)
):
    """Create a new case (reasoning context)"""
    client = get_admin_client()
    
    # Verify project ownership
    project = client.table("projects")\
        .select("id")\
        .eq("id", data.project_id)\
        .eq("user_id", current_user.id)\
        .single()\
        .execute()
    
    if not project.data:
        raise HTTPException(status_code=404, detail="Project not found")
    
    now = datetime.now(timezone.utc).isoformat()
    case_data = {
        "id": str(uuid.uuid4()),
        "project_id": data.project_id,
        "user_id": current_user.id,
        "name": data.name,
        "description": data.description,
        "state_summary": data.state_summary,
        "state_structured": data.state_structured,
        "created_at": now,
        "updated_at": now
    }
    
    result = client.table("cases").insert(case_data).execute()
    
    if not result.data:
        raise HTTPException(status_code=500, detail="Failed to create case")
    
    return CaseResponse(**result.data[0])


@router.get("", response_model=List[CaseResponse])
async def list_cases(
    project_id: str = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: AuthUser = Depends(get_current_user)
):
    """List cases for current user"""
    client = get_admin_client()
    
    query = client.table("cases")\
        .select("*")\
        .eq("user_id", current_user.id)
    
    if project_id:
        query = query.eq("project_id", project_id)
    
    result = query.order("created_at", desc=True)\
        .range(offset, offset + limit - 1)\
        .execute()
    
    return [CaseResponse(**c) for c in result.data]


@router.get("/{case_id}", response_model=CaseResponse)
async def get_case(
    case_id: str,
    current_user: AuthUser = Depends(get_current_user)
):
    """Get a specific case"""
    client = get_admin_client()
    
    result = client.table("cases")\
        .select("*")\
        .eq("id", case_id)\
        .eq("user_id", current_user.id)\
        .single()\
        .execute()
    
    if not result.data:
        raise HTTPException(status_code=404, detail="Case not found")
    
    return CaseResponse(**result.data)


@router.patch("/{case_id}", response_model=CaseResponse)
async def update_case(
    case_id: str,
    data: CaseUpdate,
    current_user: AuthUser = Depends(get_current_user)
):
    """Update a case"""
    client = get_admin_client()
    
    # Verify ownership
    existing = client.table("cases")\
        .select("id")\
        .eq("id", case_id)\
        .eq("user_id", current_user.id)\
        .single()\
        .execute()
    
    if not existing.data:
        raise HTTPException(status_code=404, detail="Case not found")
    
    now = datetime.now(timezone.utc).isoformat()
    update_data = data.model_dump(exclude_unset=True)
    update_data["updated_at"] = now
    
    result = client.table("cases")\
        .update(update_data)\
        .eq("id", case_id)\
        .execute()
    
    if not result.data:
        raise HTTPException(status_code=500, detail="Failed to update case")
    
    # Log event
    event = {
        "id": str(uuid.uuid4()),
        "case_id": case_id,
        "user_id": current_user.id,
        "event_type": EventType.CASE_UPDATED.value,
        "event_data": {"fields_updated": list(update_data.keys())},
        "created_at": now
    }
    client.table("case_events").insert(event).execute()
    
    return CaseResponse(**result.data[0])


@router.delete("/{case_id}")
async def delete_case(
    case_id: str,
    current_user: AuthUser = Depends(get_current_user)
):
    """Delete a case and its events"""
    client = get_admin_client()
    
    existing = client.table("cases")\
        .select("id")\
        .eq("id", case_id)\
        .eq("user_id", current_user.id)\
        .single()\
        .execute()
    
    if not existing.data:
        raise HTTPException(status_code=404, detail="Case not found")
    
    # Delete events
    client.table("case_events").delete().eq("case_id", case_id).execute()
    
    # Delete threads
    client.table("tp_threads").delete().eq("case_id", case_id).execute()
    
    # Delete case
    client.table("cases").delete().eq("id", case_id).execute()
    
    return {"message": "Case deleted successfully"}
