"""
Reasoning Engines Router

API endpoints for:
- Initial Turning Point Selector (Engine A)
- Suggest-Next TP Engine (Engine B)
"""
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
import logging

from services.auth import get_current_user, AuthUser
from services.engines import get_reasoning_engines

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/engines", tags=["Reasoning Engines"])


# ============ Request/Response Schemas ============

class InitialTPRequest(BaseModel):
    """Request for Initial TP Selector"""
    caseId: str = Field(..., alias="caseId")
    artifactId: str = Field(..., alias="artifactId")
    
    class Config:
        populate_by_name = True


class InitialTPResponse(BaseModel):
    """Response from Initial TP Selector"""
    primary_turning_point_id: Optional[str]
    secondary_turning_point_ids: List[str]
    explanations: List[str]
    ranking_trace: Dict[str, Any]
    engine_run_id: str


class SuggestNextRequest(BaseModel):
    """Request for Suggest-Next Engine"""
    caseId: str = Field(..., alias="caseId")
    artifactId: str = Field(..., alias="artifactId")
    currentTurningPointId: str = Field(..., alias="currentTurningPointId")
    scope: str = Field("active", description="'active' or 'global'")
    
    class Config:
        populate_by_name = True


class RecommendationItem(BaseModel):
    """Single recommendation from Suggest-Next"""
    turning_point_id: str
    why_now: str
    what_it_narrows: str
    first_question: str


class SuggestNextResponse(BaseModel):
    """Response from Suggest-Next Engine"""
    recommendations: List[RecommendationItem]
    excluded_ids: List[str]
    ranking_trace: Dict[str, Any]
    engine_run_id: str


class EngineRunResponse(BaseModel):
    """Engine run audit record"""
    id: str
    case_id: str
    artifact_id: Optional[str]
    engine: str
    input: Dict[str, Any]
    output: Dict[str, Any]
    ranking_trace: Dict[str, Any]
    created_at: str


# ============ Endpoints ============

@router.post("/initial-tp", response_model=InitialTPResponse)
async def initial_tp_selector(
    data: InitialTPRequest,
    current_user: AuthUser = Depends(get_current_user)
):
    """
    ENGINE A - Initial Turning Point Selector
    
    Suggests where to start within an artifact's equalized Turning Points.
    
    Called when:
    - User switches to a new active source artifact
    - User creates a new case and selects an artifact
    
    Returns:
    - primary_turning_point_id: Best starting point
    - secondary_turning_point_ids: Alternative options (max 2)
    - explanations: One sentence each explaining selections
    - ranking_trace: Full audit trail of scoring
    
    RULES:
    - Only uses canonical equalized Turning Points
    - Never uses tp_candidates for ranking
    - Deterministic ordering guaranteed
    """
    logger.info(f"Initial TP request: case={data.caseId}, artifact={data.artifactId}")
    
    try:
        engines = get_reasoning_engines(current_user.id)
        result = await engines.initial_tp_selector(
            case_id=data.caseId,
            artifact_id=data.artifactId
        )
        
        return InitialTPResponse(
            primary_turning_point_id=result.primary_turning_point_id,
            secondary_turning_point_ids=result.secondary_turning_point_ids,
            explanations=result.explanations,
            ranking_trace=result.ranking_trace,
            engine_run_id=result.engine_run_id
        )
        
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Initial TP selector error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Engine error: {str(e)}")


@router.post("/suggest-next", response_model=SuggestNextResponse)
async def suggest_next_tp(
    data: SuggestNextRequest,
    current_user: AuthUser = Depends(get_current_user)
):
    """
    ENGINE B - Suggest-Next TP Engine (Convergence)
    
    Suggests what TP to consider next based on probability convergence.
    
    Args:
    - caseId: Current case being worked on
    - artifactId: Active artifact ID
    - currentTurningPointId: TP user is currently working with
    - scope: "active" (same artifact only) or "global" (all TPs)
    
    Returns:
    - recommendations: Top 3 ranked TPs with explanations
    - excluded_ids: TPs excluded from consideration (recent path, loops)
    - ranking_trace: Full audit trail of scoring
    
    RULES:
    - Only uses canonical equalized Turning Points
    - Never uses tp_candidates for ranking
    - Avoids recently used TPs (via case_events)
    - Avoids loops (via tp_links)
    - Deterministic ordering guaranteed
    """
    logger.info(
        f"Suggest-Next request: case={data.caseId}, artifact={data.artifactId}, "
        f"current_tp={data.currentTurningPointId}, scope={data.scope}"
    )
    
    # Validate scope
    if data.scope not in ("active", "global"):
        raise HTTPException(
            status_code=400, 
            detail="scope must be 'active' or 'global'"
        )
    
    try:
        engines = get_reasoning_engines(current_user.id)
        result = await engines.suggest_next_tp(
            case_id=data.caseId,
            artifact_id=data.artifactId,
            current_turning_point_id=data.currentTurningPointId,
            scope=data.scope
        )
        
        return SuggestNextResponse(
            recommendations=[
                RecommendationItem(
                    turning_point_id=r.turning_point_id,
                    why_now=r.why_now,
                    what_it_narrows=r.what_it_narrows,
                    first_question=r.first_question
                )
                for r in result.recommendations
            ],
            excluded_ids=result.excluded_ids,
            ranking_trace=result.ranking_trace,
            engine_run_id=result.engine_run_id
        )
        
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Suggest-Next engine error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Engine error: {str(e)}")


@router.get("/runs", response_model=List[EngineRunResponse])
async def list_engine_runs(
    case_id: Optional[str] = None,
    engine: Optional[str] = None,
    limit: int = 20,
    current_user: AuthUser = Depends(get_current_user)
):
    """
    List engine runs for audit/debugging.
    
    Filters:
    - case_id: Filter by specific case
    - engine: Filter by engine type ('initial_tp' or 'suggest_next')
    """
    from services.supabase_client import get_admin_client
    
    client = get_admin_client()
    
    # Build query - join with cases to verify ownership
    query = client.table("engine_runs")\
        .select("*, cases!inner(user_id)")\
        .eq("cases.user_id", current_user.id)
    
    if case_id:
        query = query.eq("case_id", case_id)
    
    if engine:
        if engine not in ("initial_tp", "suggest_next"):
            raise HTTPException(
                status_code=400,
                detail="engine must be 'initial_tp' or 'suggest_next'"
            )
        query = query.eq("engine", engine)
    
    result = query.order("created_at", desc=True)\
        .limit(limit)\
        .execute()
    
    # Remove nested cases data before returning
    runs = []
    for row in result.data or []:
        row.pop("cases", None)
        runs.append(EngineRunResponse(**row))
    
    return runs


@router.get("/runs/{run_id}", response_model=EngineRunResponse)
async def get_engine_run(
    run_id: str,
    current_user: AuthUser = Depends(get_current_user)
):
    """Get a specific engine run by ID"""
    from services.supabase_client import get_admin_client
    
    client = get_admin_client()
    
    result = client.table("engine_runs")\
        .select("*, cases!inner(user_id)")\
        .eq("id", run_id)\
        .eq("cases.user_id", current_user.id)\
        .single()\
        .execute()
    
    if not result.data:
        raise HTTPException(status_code=404, detail="Engine run not found")
    
    result.data.pop("cases", None)
    return EngineRunResponse(**result.data)
