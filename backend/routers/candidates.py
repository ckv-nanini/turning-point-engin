"""
TP Candidates router
Extract and manage turning point candidates
"""
from fastapi import APIRouter, HTTPException, Depends, Query, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from typing import List, Optional
from datetime import datetime, timezone
import uuid
import logging

from models.schemas import (
    TPCandidateResponse, ExtractionRequest, ExtractionResponse,
    BilledExtractionRequest, BilledExtractionResponse
)
from services.auth import get_current_user, AuthUser
from services.supabase_client import get_admin_client
from services.extractor import extract_candidates_from_chunks
from services.billing import get_billing_service, BudgetExhaustedError
from services.cost_calculator import estimate_tokens_from_text, estimate_cost_cents
from config import settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/candidates", tags=["TP Candidates"])
security = HTTPBearer()


@router.post("/extract", response_model=ExtractionResponse)
async def extract_candidates(
    data: ExtractionRequest,
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Extract turning point candidates from artifact chunks using LLM.
    NOTE: This endpoint does NOT enforce billing. Use /extract-billed for billed extraction.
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


@router.post("/extract-billed", response_model=BilledExtractionResponse)
async def extract_candidates_billed(
    data: BilledExtractionRequest,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Extract turning point candidates with billing enforcement.
    Charges against the case's budget cap (300 cents default).
    
    This endpoint enforces:
    1. authorize_usage before LLM call
    2. finalize_usage after LLM call
    3. Budget cap enforcement per case
    """
    client = get_admin_client()
    access_token = credentials.credentials
    
    # Verify artifact ownership
    artifact = client.table("artifacts")\
        .select("id, user_id, text_content")\
        .eq("id", data.artifact_id)\
        .eq("user_id", current_user.id)\
        .single()\
        .execute()
    
    if not artifact.data:
        raise HTTPException(status_code=404, detail="Artifact not found")
    
    # Verify case ownership and get budget info
    case = client.table("cases")\
        .select("id, user_id, budget_cap_cents, budget_spent_cents, budget_status")\
        .eq("id", data.case_id)\
        .eq("user_id", current_user.id)\
        .single()\
        .execute()
    
    if not case.data:
        raise HTTPException(status_code=404, detail="Case not found")
    
    if case.data["budget_status"] != "active":
        raise HTTPException(
            status_code=402,
            detail=f"Case budget {case.data['budget_status']}. Spent: {case.data['budget_spent_cents']} / {case.data['budget_cap_cents']} cents"
        )
    
    # Get chunks to process
    query = client.table("artifact_chunks")\
        .select("*")\
        .eq("artifact_id", data.artifact_id)
    
    if data.chunk_ids:
        query = query.in_("id", data.chunk_ids)
    
    chunks_result = query.order("chunk_index").execute()
    
    if not chunks_result.data:
        return BilledExtractionResponse(
            artifact_id=data.artifact_id,
            case_id=data.case_id,
            candidates_count=0,
            candidates=[],
            usage={"cost_cents": 0, "remaining_cents": case.data["budget_cap_cents"] - case.data["budget_spent_cents"]}
        )
    
    # Initialize billing service
    billing = get_billing_service(access_token)
    
    # Calculate estimated cost for all chunks
    total_text = " ".join([c.get("text", "") for c in chunks_result.data])
    estimated_tokens = estimate_tokens_from_text(total_text)
    estimated_cost = estimate_cost_cents(settings.LLM_MODEL, estimated_tokens, estimated_output_tokens=2000)
    
    # Generate request ID for idempotency
    request_id = billing.generate_request_id()
    
    # Authorize usage
    auth_result = billing.authorize_usage(
        case_id=data.case_id,
        request_id=request_id,
        action="candidates_extract",
        estimated_cost_cents=estimated_cost,
        model=settings.LLM_MODEL,
        meta={"artifact_id": data.artifact_id, "chunk_count": len(chunks_result.data)}
    )
    
    if not auth_result.ok:
        raise HTTPException(
            status_code=402,
            detail=auth_result.error or "Budget authorization failed"
        )
    
    try:
        # Extract candidates using LLM
        raw_candidates = await extract_candidates_from_chunks(
            chunks=chunks_result.data,
            artifact_id=data.artifact_id
        )
        
        # Calculate actual cost (simplified)
        output_text = str(raw_candidates)
        output_tokens = estimate_tokens_from_text(output_text)
        from services.cost_calculator import calculate_cost_cents
        actual_cost = calculate_cost_cents(settings.LLM_MODEL, estimated_tokens, output_tokens)
        
        # Finalize usage
        final_result = billing.finalize_usage(
            request_id=request_id,
            input_tokens=estimated_tokens,
            output_tokens=output_tokens,
            final_cost_cents=actual_cost
        )
        
    except BudgetExhaustedError as e:
        raise HTTPException(status_code=402, detail=str(e))
    except Exception as e:
        # Void the reservation on failure
        billing.void_usage(request_id)
        logger.error(f"Billed extraction failed: {str(e)}")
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
    
    logger.info(f"Billed extraction: {len(stored_candidates)} candidates, cost: {actual_cost} cents")
    
    return BilledExtractionResponse(
        artifact_id=data.artifact_id,
        case_id=data.case_id,
        candidates_count=len(stored_candidates),
        candidates=stored_candidates,
        usage={
            "request_id": request_id,
            "cost_cents": actual_cost,
            "input_tokens": estimated_tokens,
            "output_tokens": output_tokens,
            "spent_cents": final_result.spent,
            "remaining_cents": final_result.remaining
        }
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
