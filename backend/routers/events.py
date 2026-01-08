"""
Case Events router
Append-only event log for cases
"""
from fastapi import APIRouter, HTTPException, Depends, Query
from typing import List
from datetime import datetime, timezone
import uuid

from models.schemas import CaseEventCreate, CaseEventResponse
from services.auth import get_current_user, AuthUser
from services.supabase_client import get_admin_client

router = APIRouter(prefix="/events", tags=["Case Events"])


@router.post("", response_model=CaseEventResponse)
async def create_event(
    data: CaseEventCreate,
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Log a case event (append-only).
    Events are immutable once created.
    """
    client = get_admin_client()
    
    # Verify case ownership
    case = client.table("cases")\
        .select("id")\
        .eq("id", data.case_id)\
        .eq("user_id", current_user.id)\
        .single()\
        .execute()
    
    if not case.data:
        raise HTTPException(status_code=404, detail="Case not found")
    
    event_data = {
        "id": str(uuid.uuid4()),
        "case_id": data.case_id,
        "user_id": current_user.id,
        "event_type": data.event_type.value,
        "event_data": data.event_data,
        "reference_id": data.reference_id,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    
    result = client.table("case_events").insert(event_data).execute()
    
    if not result.data:
        raise HTTPException(status_code=500, detail="Failed to create event")
    
    return CaseEventResponse(**result.data[0])


@router.get("", response_model=List[CaseEventResponse])
async def list_events(
    case_id: str,
    event_type: str = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    current_user: AuthUser = Depends(get_current_user)
):
    """
    List events for a case (ordered by creation time).
    Events are immutable and ordered.
    """
    client = get_admin_client()
    
    # Verify case ownership
    case = client.table("cases")\
        .select("id")\
        .eq("id", case_id)\
        .eq("user_id", current_user.id)\
        .single()\
        .execute()
    
    if not case.data:
        raise HTTPException(status_code=404, detail="Case not found")
    
    query = client.table("case_events")\
        .select("*")\
        .eq("case_id", case_id)
    
    if event_type:
        query = query.eq("event_type", event_type)
    
    result = query.order("created_at")\
        .range(offset, offset + limit - 1)\
        .execute()
    
    return [CaseEventResponse(**e) for e in result.data]


@router.get("/{event_id}", response_model=CaseEventResponse)
async def get_event(
    event_id: str,
    current_user: AuthUser = Depends(get_current_user)
):
    """Get a specific event"""
    client = get_admin_client()
    
    result = client.table("case_events")\
        .select("*")\
        .eq("id", event_id)\
        .eq("user_id", current_user.id)\
        .single()\
        .execute()
    
    if not result.data:
        raise HTTPException(status_code=404, detail="Event not found")
    
    return CaseEventResponse(**result.data)


# Note: No update or delete endpoints - events are immutable
