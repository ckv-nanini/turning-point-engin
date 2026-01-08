"""
TP Threads router
Manage turning point threads (case + TP + conclusions)
"""
from fastapi import APIRouter, HTTPException, Depends, Query
from typing import List
from datetime import datetime, timezone
import uuid

from models.schemas import TPThreadCreate, TPThreadUpdate, TPThreadResponse, EventType
from services.auth import get_current_user, AuthUser
from services.supabase_client import get_admin_client

router = APIRouter(prefix="/threads", tags=["TP Threads"])


@router.post("", response_model=TPThreadResponse)
async def create_thread(
    data: TPThreadCreate,
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Create a TP thread representing the application of a 
    turning point to a case with conclusions.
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
    
    # Verify turning point ownership
    tp = client.table("turning_points")\
        .select("id, title")\
        .eq("id", data.turning_point_id)\
        .eq("user_id", current_user.id)\
        .single()\
        .execute()
    
    if not tp.data:
        raise HTTPException(status_code=404, detail="Turning point not found")
    
    now = datetime.now(timezone.utc).isoformat()
    thread_data = {
        "id": str(uuid.uuid4()),
        "case_id": data.case_id,
        "turning_point_id": data.turning_point_id,
        "user_id": current_user.id,
        "conclusions": data.conclusions,
        "conclusions_structured": data.conclusions_structured,
        "created_at": now,
        "updated_at": now
    }
    
    result = client.table("tp_threads").insert(thread_data).execute()
    
    if not result.data:
        raise HTTPException(status_code=500, detail="Failed to create thread")
    
    # Log events
    events = [
        {
            "id": str(uuid.uuid4()),
            "case_id": data.case_id,
            "user_id": current_user.id,
            "event_type": EventType.TP_OPENED.value,
            "event_data": {"turning_point_id": data.turning_point_id, "title": tp.data["title"]},
            "reference_id": thread_data["id"],
            "created_at": now
        },
        {
            "id": str(uuid.uuid4()),
            "case_id": data.case_id,
            "user_id": current_user.id,
            "event_type": EventType.THREAD_CREATED.value,
            "event_data": {"thread_id": thread_data["id"]},
            "reference_id": thread_data["id"],
            "created_at": now
        }
    ]
    client.table("case_events").insert(events).execute()
    
    return TPThreadResponse(**result.data[0])


@router.get("", response_model=List[TPThreadResponse])
async def list_threads(
    case_id: str = None,
    turning_point_id: str = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: AuthUser = Depends(get_current_user)
):
    """List TP threads for current user"""
    client = get_admin_client()
    
    query = client.table("tp_threads")\
        .select("*")\
        .eq("user_id", current_user.id)
    
    if case_id:
        query = query.eq("case_id", case_id)
    
    if turning_point_id:
        query = query.eq("turning_point_id", turning_point_id)
    
    result = query.order("created_at", desc=True)\
        .range(offset, offset + limit - 1)\
        .execute()
    
    return [TPThreadResponse(**t) for t in result.data]


@router.get("/{thread_id}", response_model=TPThreadResponse)
async def get_thread(
    thread_id: str,
    current_user: AuthUser = Depends(get_current_user)
):
    """Get a specific thread"""
    client = get_admin_client()
    
    result = client.table("tp_threads")\
        .select("*")\
        .eq("id", thread_id)\
        .eq("user_id", current_user.id)\
        .single()\
        .execute()
    
    if not result.data:
        raise HTTPException(status_code=404, detail="Thread not found")
    
    return TPThreadResponse(**result.data)


@router.patch("/{thread_id}", response_model=TPThreadResponse)
async def update_thread(
    thread_id: str,
    data: TPThreadUpdate,
    current_user: AuthUser = Depends(get_current_user)
):
    """Update thread conclusions"""
    client = get_admin_client()
    
    existing = client.table("tp_threads")\
        .select("id, case_id")\
        .eq("id", thread_id)\
        .eq("user_id", current_user.id)\
        .single()\
        .execute()
    
    if not existing.data:
        raise HTTPException(status_code=404, detail="Thread not found")
    
    now = datetime.now(timezone.utc).isoformat()
    update_data = data.model_dump(exclude_unset=True)
    update_data["updated_at"] = now
    
    result = client.table("tp_threads")\
        .update(update_data)\
        .eq("id", thread_id)\
        .execute()
    
    if not result.data:
        raise HTTPException(status_code=500, detail="Failed to update thread")
    
    # Log event
    event = {
        "id": str(uuid.uuid4()),
        "case_id": existing.data["case_id"],
        "user_id": current_user.id,
        "event_type": EventType.TP_APPLIED.value,
        "event_data": {"thread_id": thread_id, "updates": list(update_data.keys())},
        "reference_id": thread_id,
        "created_at": now
    }
    client.table("case_events").insert(event).execute()
    
    return TPThreadResponse(**result.data[0])


@router.delete("/{thread_id}")
async def delete_thread(
    thread_id: str,
    current_user: AuthUser = Depends(get_current_user)
):
    """Delete a thread"""
    client = get_admin_client()
    
    existing = client.table("tp_threads")\
        .select("id")\
        .eq("id", thread_id)\
        .eq("user_id", current_user.id)\
        .single()\
        .execute()
    
    if not existing.data:
        raise HTTPException(status_code=404, detail="Thread not found")
    
    client.table("tp_threads").delete().eq("id", thread_id).execute()
    
    return {"message": "Thread deleted successfully"}
