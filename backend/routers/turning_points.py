"""
Turning Points router
Equalization, promotion, and management of canonical turning points
Phase 4B: Expand endpoint
"""
from fastapi import APIRouter, HTTPException, Depends, Query
from typing import List, Optional
from datetime import datetime, timezone
import uuid
import logging

from models.schemas import (
    TurningPointCreate, TurningPointResponse,
    PromotionRequest, PromotionResponse,
    CaseEventCreate, EventType,
    ExpandRequest, ExpandResponse
)
from services.auth import get_current_user, AuthUser
from services.supabase_client import get_admin_client
from services.equalizer import equalize_turning_point, EqualizationError

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/turning-points", tags=["Turning Points"])


def log_event(client, user_id: str, case_id: Optional[str], event_type: str, event_data: dict, reference_id: str = None):
    """Helper to log case events"""
    if not case_id:
        return  # Skip if no case context
    
    event = {
        "id": str(uuid.uuid4()),
        "case_id": case_id,
        "user_id": user_id,
        "event_type": event_type,
        "event_data": event_data,
        "reference_id": reference_id,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    client.table("case_events").insert(event).execute()


@router.post("/promote", response_model=PromotionResponse)
async def promote_candidate(
    data: PromotionRequest,
    case_id: Optional[str] = None,
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Promote a candidate to canonical turning point.
    This MUST pass through the equalizer - no bypass allowed.
    
    Promotion = equalize → validate → persist
    """
    client = get_admin_client()
    
    # Get candidate
    candidate = client.table("tp_candidates")\
        .select("*")\
        .eq("id", data.candidate_id)\
        .eq("user_id", current_user.id)\
        .single()\
        .execute()
    
    if not candidate.data:
        raise HTTPException(status_code=404, detail="Candidate not found")
    
    # Run through equalizer (NON-BYPASSABLE)
    try:
        canonical = equalize_turning_point(candidate.data)
    except EqualizationError as e:
        logger.warning(f"Promotion failed for candidate {data.candidate_id}: {e.errors}")
        return PromotionResponse(
            success=False,
            turning_point=None,
            errors=e.errors
        )
    
    # Persist canonical turning point
    now = datetime.now(timezone.utc).isoformat()
    tp_data = canonical.to_dict()
    tp_data["id"] = str(uuid.uuid4())
    tp_data["user_id"] = current_user.id
    # Link to source artifact from candidate
    tp_data["artifact_id"] = candidate.data.get("artifact_id")
    tp_data["equalized_at"] = now
    tp_data["created_at"] = now
    tp_data["updated_at"] = now
    
    result = client.table("turning_points").insert(tp_data).execute()
    
    if not result.data:
        raise HTTPException(status_code=500, detail="Failed to store turning point")
    
    # Log event if case context provided
    log_event(
        client, current_user.id, case_id,
        EventType.TP_PROMOTED.value,
        {"candidate_id": data.candidate_id, "title": canonical.title},
        tp_data["id"]
    )
    
    logger.info(f"Promoted candidate {data.candidate_id} to turning point {tp_data['id']}")
    
    return PromotionResponse(
        success=True,
        turning_point=TurningPointResponse(**result.data[0]),
        errors=[]
    )


@router.post("", response_model=TurningPointResponse)
async def create_turning_point(
    data: TurningPointCreate,
    case_id: Optional[str] = None,
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Create a new canonical turning point directly.
    This MUST pass through the equalizer - no bypass allowed.
    """
    client = get_admin_client()
    
    # Prepare input for equalizer
    raw_input = data.model_dump()
    if data.provenance:
        raw_input["provenance"] = {
            "artifact_id": data.provenance.artifact_id,
            "supporting_chunk_ids": data.provenance.supporting_chunk_ids,
            "origin": data.provenance.origin
        }
    
    # Run through equalizer (NON-BYPASSABLE)
    try:
        canonical = equalize_turning_point(raw_input)
    except EqualizationError as e:
        raise HTTPException(
            status_code=400,
            detail={"message": "Equalization failed", "errors": e.errors}
        )
    
    # Persist
    now = datetime.now(timezone.utc).isoformat()
    tp_data = canonical.to_dict()
    tp_data["id"] = str(uuid.uuid4())
    tp_data["user_id"] = current_user.id
    tp_data["artifact_id"] = data.artifact_id  # Link to source artifact
    tp_data["equalized_at"] = now
    tp_data["created_at"] = now
    tp_data["updated_at"] = now
    
    result = client.table("turning_points").insert(tp_data).execute()
    
    if not result.data:
        raise HTTPException(status_code=500, detail="Failed to store turning point")
    
    # Log event
    log_event(
        client, current_user.id, case_id,
        EventType.TP_PROMOTED.value,
        {"title": canonical.title, "source": "manual"},
        tp_data["id"]
    )
    
    return TurningPointResponse(**result.data[0])


@router.get("", response_model=List[TurningPointResponse])
async def list_turning_points(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: AuthUser = Depends(get_current_user)
):
    """List all canonical turning points for current user"""
    client = get_admin_client()
    
    result = client.table("turning_points")\
        .select("*")\
        .eq("user_id", current_user.id)\
        .order("created_at", desc=True)\
        .range(offset, offset + limit - 1)\
        .execute()
    
    return [TurningPointResponse(**tp) for tp in result.data]


@router.get("/{tp_id}", response_model=TurningPointResponse)
async def get_turning_point(
    tp_id: str,
    current_user: AuthUser = Depends(get_current_user)
):
    """Get a specific canonical turning point"""
    client = get_admin_client()
    
    result = client.table("turning_points")\
        .select("*")\
        .eq("id", tp_id)\
        .eq("user_id", current_user.id)\
        .single()\
        .execute()
    
    if not result.data:
        raise HTTPException(status_code=404, detail="Turning point not found")
    
    return TurningPointResponse(**result.data)


@router.delete("/{tp_id}")
async def delete_turning_point(
    tp_id: str,
    current_user: AuthUser = Depends(get_current_user)
):
    """Delete a canonical turning point"""
    client = get_admin_client()
    
    existing = client.table("turning_points")\
        .select("id")\
        .eq("id", tp_id)\
        .eq("user_id", current_user.id)\
        .single()\
        .execute()
    
    if not existing.data:
        raise HTTPException(status_code=404, detail="Turning point not found")
    
    client.table("turning_points").delete().eq("id", tp_id).execute()
    
    return {"message": "Turning point deleted successfully"}



# ============ Phase 4B: Expand Endpoint ============

@router.post("/{tp_id}/expand", response_model=ExpandResponse)
async def expand_turning_point(
    tp_id: str,
    request: ExpandRequest,
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Generate expanded explanation for a Turning Point.
    
    Phase 4B Rules:
    - Uses ONLY equalized TP fields + provenance chunks
    - Does NOT generate case advice
    - Does NOT mutate CaseState
    - Caches expanded explanation by turning_point_id
    
    If case_id is provided, billing will be applied.
    """
    from services.expand_apply import get_expand_service
    
    try:
        service = get_expand_service(current_user.access_token)
        result = await service.expand(
            tp_id=tp_id,
            user_id=current_user.id,
            case_id=request.case_id,
            force_refresh=request.force_refresh
        )
        return ExpandResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Expand failed for {tp_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Expansion failed: {str(e)}")
