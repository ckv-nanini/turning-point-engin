"""
TP Candidates router
Extract and manage turning point candidates
"""
from fastapi import APIRouter, HTTPException, Depends, Query
from typing import List, Optional
from datetime import datetime, timezone
import uuid
import logging

from models.schemas import TPCandidateResponse, ExtractionRequest, ExtractionResponse
from services.auth import get_current_user, AuthUser
from services.supabase_client import get_admin_client
from services.extractor import extract_candidates_from_chunks

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/candidates", tags=["TP Candidates"])


@router.post("/extract", response_model=ExtractionResponse)
async def extract_candidates(
    data: ExtractionRequest,
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Extract turning point candidates from artifact chunks using LLM.
    Candidates are stored as UNTRUSTED and should never be used
    for reasoning, ranking, or display without equalization.
    """
    client = get_admin_client()
    
    # Verify artifact ownership
    artifact = client.table("artifacts")\
        .select("id, user_id")\
        .eq("id", data.artifact_id)\
        .eq("user_id", current_user.id)\
        .single()\
        .execute()
    
    if not artifact.data:
        raise HTTPException(status_code=404, detail="Artifact not found")
    
    # Get chunks to process
    query = client.table("artifact_chunks")\
        .select("*")\
        .eq("artifact_id", data.artifact_id)
    
    if data.chunk_ids:
        query = query.in_("id", data.chunk_ids)
    
    chunks_result = query.order("chunk_index").execute()
    
    if not chunks_result.data:
        return ExtractionResponse(
            artifact_id=data.artifact_id,
            candidates_count=0,
            candidates=[]
        )
    
    # Extract candidates using LLM
    try:
        raw_candidates = await extract_candidates_from_chunks(
            chunks=chunks_result.data,
            artifact_id=data.artifact_id
        )
    except Exception as e:
        logger.error(f"Extraction failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Extraction failed: {str(e)}")
    
    # Store candidates in database
    now = datetime.now(timezone.utc).isoformat()
    stored_candidates = []
    
    for candidate in raw_candidates:
        candidate_record = {
            "id": str(uuid.uuid4()),
            "artifact_id": data.artifact_id,
            "user_id": current_user.id,
            "title": candidate.get("title", "Untitled"),
            "core_claim": candidate.get("core_claim", ""),
            "mechanism_vector": candidate.get("mechanism_vector", []),
            "conditions": candidate.get("conditions", []),
            "signals": candidate.get("signals", []),
            "actions": candidate.get("actions", []),
            "contraindications": candidate.get("contraindications", []),
            "confidence_band": candidate.get("confidence_band", "low"),
            "centrality_band": candidate.get("centrality_band", "edge"),
            "provenance": candidate.get("provenance"),
            "is_trusted": False,
            "validation_errors": candidate.get("validation_errors", []),
            "created_at": now
        }
        
        result = client.table("tp_candidates").insert(candidate_record).execute()
        
        if result.data:
            stored_candidates.append(TPCandidateResponse(**result.data[0]))
    
    logger.info(f"Extracted and stored {len(stored_candidates)} candidates from artifact {data.artifact_id}")
    
    return ExtractionResponse(
        artifact_id=data.artifact_id,
        candidates_count=len(stored_candidates),
        candidates=stored_candidates
    )


@router.get("", response_model=List[TPCandidateResponse])
async def list_candidates(
    artifact_id: Optional[str] = None,
    valid_only: bool = False,
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: AuthUser = Depends(get_current_user)
):
    """List TP candidates for current user"""
    client = get_admin_client()
    
    query = client.table("tp_candidates")\
        .select("*")\
        .eq("user_id", current_user.id)
    
    if artifact_id:
        query = query.eq("artifact_id", artifact_id)
    
    if valid_only:
        query = query.eq("validation_errors", [])
    
    result = query.order("created_at", desc=True)\
        .range(offset, offset + limit - 1)\
        .execute()
    
    return [TPCandidateResponse(**c) for c in result.data]


@router.get("/{candidate_id}", response_model=TPCandidateResponse)
async def get_candidate(
    candidate_id: str,
    current_user: AuthUser = Depends(get_current_user)
):
    """Get a specific candidate"""
    client = get_admin_client()
    
    result = client.table("tp_candidates")\
        .select("*")\
        .eq("id", candidate_id)\
        .eq("user_id", current_user.id)\
        .single()\
        .execute()
    
    if not result.data:
        raise HTTPException(status_code=404, detail="Candidate not found")
    
    return TPCandidateResponse(**result.data)


@router.delete("/{candidate_id}")
async def delete_candidate(
    candidate_id: str,
    current_user: AuthUser = Depends(get_current_user)
):
    """Delete a candidate"""
    client = get_admin_client()
    
    # Verify ownership
    existing = client.table("tp_candidates")\
        .select("id")\
        .eq("id", candidate_id)\
        .eq("user_id", current_user.id)\
        .single()\
        .execute()
    
    if not existing.data:
        raise HTTPException(status_code=404, detail="Candidate not found")
    
    client.table("tp_candidates").delete().eq("id", candidate_id).execute()
    
    return {"message": "Candidate deleted successfully"}
