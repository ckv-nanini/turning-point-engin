"""
Billing router
Endpoints for budget management and usage tracking
"""
from fastapi import APIRouter, HTTPException, Depends, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from typing import List, Optional
from datetime import datetime, timezone
import logging

from models.schemas import (
    CaseBudgetResponse, UsageLedgerEntry,
    AuthorizeUsageRequest, AuthorizeUsageResponse,
    FinalizeUsageRequest, FinalizeUsageResponse
)
from services.auth import get_current_user, AuthUser
from services.supabase_client import get_admin_client
from services.billing import get_billing_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/billing", tags=["Billing"])
security = HTTPBearer()


@router.get("/cases/{case_id}/budget", response_model=CaseBudgetResponse)
async def get_case_budget(
    case_id: str,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    current_user: AuthUser = Depends(get_current_user)
):
    """Get budget status for a case"""
    billing = get_billing_service(credentials.credentials)
    result = billing.get_case_budget(case_id)
    
    if not result.get("ok"):
        raise HTTPException(status_code=404, detail=result.get("error", "Case not found"))
    
    return CaseBudgetResponse(
        id=case_id,
        budget_cap_cents=result["budget_cap_cents"],
        budget_spent_cents=result["budget_spent_cents"],
        budget_remaining_cents=result["budget_remaining_cents"],
        budget_status=result["budget_status"]
    )


@router.get("/cases/{case_id}/usage", response_model=List[UsageLedgerEntry])
async def get_case_usage(
    case_id: str,
    status: Optional[str] = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: AuthUser = Depends(get_current_user)
):
    """Get usage ledger entries for a case"""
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
    
    query = client.table("usage_ledger")\
        .select("*")\
        .eq("case_id", case_id)\
        .eq("user_id", current_user.id)
    
    if status:
        query = query.eq("status", status)
    
    result = query.order("created_at", desc=True)\
        .range(offset, offset + limit - 1)\
        .execute()
    
    return [UsageLedgerEntry(**entry) for entry in result.data]


@router.get("/usage", response_model=List[UsageLedgerEntry])
async def get_user_usage(
    status: Optional[str] = None,
    action: Optional[str] = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: AuthUser = Depends(get_current_user)
):
    """Get all usage ledger entries for current user"""
    client = get_admin_client()
    
    query = client.table("usage_ledger")\
        .select("*")\
        .eq("user_id", current_user.id)
    
    if status:
        query = query.eq("status", status)
    
    if action:
        query = query.eq("action", action)
    
    result = query.order("created_at", desc=True)\
        .range(offset, offset + limit - 1)\
        .execute()
    
    return [UsageLedgerEntry(**entry) for entry in result.data]


@router.post("/authorize", response_model=AuthorizeUsageResponse)
async def authorize_usage(
    data: AuthorizeUsageRequest,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Authorize budget usage before an LLM call.
    Returns a request_id for finalization.
    """
    billing = get_billing_service(credentials.credentials)
    request_id = billing.generate_request_id()
    
    result = billing.authorize_usage(
        case_id=data.case_id,
        request_id=request_id,
        action=data.action,
        estimated_cost_cents=data.estimated_cost_cents,
        model=data.model,
        meta=data.meta
    )
    
    if result.ok:
        return AuthorizeUsageResponse(
            ok=True,
            ledger_id=result.ledger_id,
            remaining_case_cents=result.remaining_case_cents
        )
    else:
        return AuthorizeUsageResponse(
            ok=False,
            error=result.error
        )


@router.post("/finalize", response_model=FinalizeUsageResponse)
async def finalize_usage(
    data: FinalizeUsageRequest,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Finalize usage after an LLM call completes.
    Updates the case budget and ledger entry.
    """
    billing = get_billing_service(credentials.credentials)
    
    result = billing.finalize_usage(
        request_id=data.request_id,
        input_tokens=data.input_tokens,
        output_tokens=data.output_tokens,
        final_cost_cents=data.final_cost_cents,
        status=data.status
    )
    
    if result.ok:
        return FinalizeUsageResponse(
            ok=True,
            spent=result.spent,
            remaining=result.remaining
        )
    else:
        return FinalizeUsageResponse(
            ok=False,
            error=result.error
        )


@router.get("/summary")
async def get_billing_summary(
    current_user: AuthUser = Depends(get_current_user)
):
    """Get billing summary for current user"""
    client = get_admin_client()
    
    # Get all cases with budget info
    cases = client.table("cases")\
        .select("id, name, budget_cap_cents, budget_spent_cents, budget_status")\
        .eq("user_id", current_user.id)\
        .execute()
    
    # Get total usage
    usage = client.table("usage_ledger")\
        .select("cost_cents, status")\
        .eq("user_id", current_user.id)\
        .eq("status", "finalized")\
        .execute()
    
    total_spent = sum(entry.get("cost_cents", 0) for entry in usage.data) if usage.data else 0
    
    # Get profile/wallet info if exists
    profile = client.table("profiles")\
        .select("wallet_balance_cents")\
        .eq("user_id", current_user.id)\
        .single()\
        .execute()
    
    wallet_balance = profile.data.get("wallet_balance_cents", 0) if profile.data else 0
    
    return {
        "user_id": current_user.id,
        "wallet_balance_cents": wallet_balance,
        "total_spent_cents": total_spent,
        "cases": [
            {
                "id": c["id"],
                "name": c["name"],
                "budget_cap_cents": c["budget_cap_cents"],
                "budget_spent_cents": c["budget_spent_cents"],
                "budget_status": c["budget_status"],
                "budget_remaining_cents": c["budget_cap_cents"] - c["budget_spent_cents"]
            }
            for c in (cases.data or [])
        ]
    }
