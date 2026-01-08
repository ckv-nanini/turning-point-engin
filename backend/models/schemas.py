"""
Pydantic schemas for API request/response models
"""
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional, Any, Dict
from datetime import datetime
from enum import Enum


# ============ Auth Schemas ============

class AuthSignup(BaseModel):
    email: str
    password: str = Field(min_length=6)


class AuthSignin(BaseModel):
    email: str
    password: str


class AuthResponse(BaseModel):
    user: Dict[str, Any]
    session: Optional[Dict[str, Any]] = None


class UserResponse(BaseModel):
    id: str
    email: str
    metadata: Optional[Dict[str, Any]] = None


# ============ Project Schemas ============

class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: Optional[str] = None


class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None


class ProjectResponse(BaseModel):
    id: str
    user_id: str
    name: str
    description: Optional[str] = None
    created_at: str
    updated_at: str


# ============ Artifact Schemas ============

class ArtifactType(str, Enum):
    PDF = "pdf"
    TEXT = "text"
    TRANSCRIPT = "transcript"


class ArtifactCreate(BaseModel):
    project_id: str
    name: str = Field(min_length=1, max_length=200)
    artifact_type: ArtifactType = ArtifactType.TEXT
    description: Optional[str] = None


class ArtifactResponse(BaseModel):
    id: str
    project_id: str
    user_id: str
    name: str
    artifact_type: str
    description: Optional[str] = None
    storage_path: Optional[str] = None
    text_content: Optional[str] = None
    chunk_count: int = 0
    is_active: bool = False
    created_at: str
    updated_at: str


# ============ Chunk Schemas ============

class ChunkResponse(BaseModel):
    id: str
    artifact_id: str
    chunk_index: int
    text: str
    token_count: int
    start_char: int
    end_char: int
    page_number: Optional[int] = None
    timecode_start: Optional[str] = None
    timecode_end: Optional[str] = None
    created_at: str


# ============ TP Candidate Schemas ============

class TPCandidateResponse(BaseModel):
    id: str
    artifact_id: str
    user_id: str
    title: str
    core_claim: str
    mechanism_vector: List[str] = []
    conditions: List[str] = []
    signals: List[str] = []
    actions: List[str] = []
    contraindications: List[str] = []
    confidence_band: str = "low"
    centrality_band: str = "edge"
    provenance: Optional[Dict[str, Any]] = None
    is_trusted: bool = False
    validation_errors: List[str] = []
    created_at: str


# ============ Turning Point Schemas ============

class ConfidenceBand(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class CentralityBand(str, Enum):
    CORE = "core"
    PRIMARY = "primary"
    SECONDARY = "secondary"
    EDGE = "edge"


class ProvenanceInput(BaseModel):
    artifact_id: str
    supporting_chunk_ids: List[str] = []
    origin: str = "manual"


class TurningPointCreate(BaseModel):
    """Input schema for creating/promoting a turning point"""
    title: str = Field(min_length=1, max_length=200)
    core_claim: str = Field(min_length=1, max_length=500)
    mechanism_vector: List[str] = []
    conditions: List[str] = []
    signals: List[str] = []
    actions: List[str] = []
    contraindications: List[str] = []
    confidence_band: ConfidenceBand = ConfidenceBand.LOW
    centrality_band: CentralityBand = CentralityBand.EDGE
    provenance: Optional[ProvenanceInput] = None
    artifact_id: Optional[str] = None  # Link to source artifact


class TurningPointResponse(BaseModel):
    id: str
    user_id: str
    artifact_id: Optional[str] = None
    title: str
    core_claim: str
    mechanism_vector: List[str] = []
    conditions: List[str] = []
    signals: List[str] = []
    actions: List[str] = []
    contraindications: List[str] = []
    confidence_band: str
    centrality_band: str
    provenance: Optional[Dict[str, Any]] = None
    equalized_at: str
    created_at: str
    updated_at: str


# ============ Case Schemas ============

class CaseCreate(BaseModel):
    project_id: str
    name: str = Field(min_length=1, max_length=200)
    description: Optional[str] = None
    state_summary: Optional[str] = None
    state_structured: Optional[Dict[str, Any]] = None


class CaseUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None
    state_summary: Optional[str] = None
    state_structured: Optional[Dict[str, Any]] = None


class CaseResponse(BaseModel):
    id: str
    project_id: str
    user_id: str
    name: str
    description: Optional[str] = None
    state_summary: Optional[str] = None
    state_structured: Optional[Dict[str, Any]] = None
    budget_cap_cents: int = 300
    budget_spent_cents: int = 0
    budget_status: str = "active"
    active_artifact_id: Optional[str] = None
    created_at: str
    updated_at: str


# ============ TP Thread Schemas ============

class TPThreadCreate(BaseModel):
    case_id: str
    turning_point_id: str
    conclusions: Optional[str] = None
    conclusions_structured: Optional[Dict[str, Any]] = None


class TPThreadUpdate(BaseModel):
    conclusions: Optional[str] = None
    conclusions_structured: Optional[Dict[str, Any]] = None


class TPThreadResponse(BaseModel):
    id: str
    case_id: str
    turning_point_id: str
    user_id: str
    conclusions: Optional[str] = None
    conclusions_structured: Optional[Dict[str, Any]] = None
    created_at: str
    updated_at: str


# ============ Case Event Schemas ============

class EventType(str, Enum):
    TP_OPENED = "tp_opened"
    TP_APPLIED = "tp_applied"
    CASE_UPDATED = "case_updated"
    SOURCE_SWITCHED = "source_switched"
    ARTIFACT_UPLOADED = "artifact_uploaded"
    CANDIDATE_EXTRACTED = "candidate_extracted"
    TP_PROMOTED = "tp_promoted"
    THREAD_CREATED = "thread_created"
    # Phase 3C additions
    CASE_TP_LINKED = "case_tp_linked"
    TP_TP_LINKED = "tp_tp_linked"
    TP_INTERACTION_SUBMITTED = "tp_interaction_submitted"
    INITIAL_TP_SUGGESTED = "initial_tp_suggested"
    # Phase 4B additions
    TP_EXPANDED = "tp_expanded"
    CASE_STATE_UPDATED = "case_state_updated"


class CaseEventCreate(BaseModel):
    case_id: str
    event_type: EventType
    event_data: Optional[Dict[str, Any]] = None
    reference_id: Optional[str] = None


class CaseEventResponse(BaseModel):
    id: str
    case_id: str
    user_id: str
    event_type: str
    event_data: Optional[Dict[str, Any]] = None
    reference_id: Optional[str] = None
    created_at: str


# ============ Extraction Schemas ============

class ExtractionRequest(BaseModel):
    artifact_id: str
    chunk_ids: Optional[List[str]] = None  # If None, process all chunks


class ExtractionResponse(BaseModel):
    artifact_id: str
    candidates_count: int
    candidates: List[TPCandidateResponse]


class BilledExtractionRequest(BaseModel):
    """Extraction request with case_id for billing"""
    artifact_id: str
    case_id: str  # Required for billing
    chunk_ids: Optional[List[str]] = None


class BilledExtractionResponse(BaseModel):
    """Extraction response with usage info"""
    artifact_id: str
    case_id: str
    candidates_count: int
    candidates: List[TPCandidateResponse]
    usage: Dict[str, Any]  # cost_cents, remaining_cents, etc.


# ============ Promotion Schemas ============

class PromotionRequest(BaseModel):
    candidate_id: str


class PromotionResponse(BaseModel):
    success: bool
    turning_point: Optional[TurningPointResponse] = None
    errors: List[str] = []


# ============ Billing Schemas ============

class BudgetStatus(str, Enum):
    ACTIVE = "active"
    EXHAUSTED = "exhausted"
    LOCKED = "locked"


class UsageStatus(str, Enum):
    RESERVED = "reserved"
    FINALIZED = "finalized"
    VOID = "void"


class ProfileResponse(BaseModel):
    user_id: str
    wallet_balance_cents: int
    created_at: str


class CaseBudgetResponse(BaseModel):
    id: str
    budget_cap_cents: int
    budget_spent_cents: int
    budget_remaining_cents: int
    budget_status: str


class UsageLedgerEntry(BaseModel):
    id: str
    user_id: str
    case_id: Optional[str]
    request_id: str
    action: str
    model: Optional[str]
    input_tokens: int
    output_tokens: int
    cost_cents: int
    status: str
    meta: Dict[str, Any]
    created_at: str


class AuthorizeUsageRequest(BaseModel):
    case_id: str
    action: str
    estimated_cost_cents: int
    model: Optional[str] = None
    meta: Optional[Dict[str, Any]] = None


class AuthorizeUsageResponse(BaseModel):
    ok: bool
    ledger_id: Optional[str] = None
    remaining_case_cents: Optional[int] = None
    error: Optional[str] = None


class FinalizeUsageRequest(BaseModel):
    request_id: str
    input_tokens: int
    output_tokens: int
    final_cost_cents: int
    status: str = "finalized"  # finalized | void


class FinalizeUsageResponse(BaseModel):
    ok: bool
    spent: int = 0
    remaining: int = 0
    error: Optional[str] = None




# ============ Phase 4B: Expand + Apply Schemas ============

class ExpandRequest(BaseModel):
    """Request to expand a Turning Point explanation"""
    case_id: Optional[str] = None  # Optional for billing
    force_refresh: bool = False  # Bypass cache


class ExpandResponse(BaseModel):
    """Expanded explanation for a Turning Point"""
    explanation: str
    key_insights: List[str] = []
    provenance_summary: str
    metadata: Dict[str, Any]
    cached: bool = False
    usage: Optional[Dict[str, Any]] = None


class ApplyRequest(BaseModel):
    """Request to Apply a Turning Point to a Case"""
    turning_point_id: str
    artifact_id: str
    user_text: str = Field(min_length=1, max_length=2000)


class ApplyResponse(BaseModel):
    """Result of applying a Turning Point to a Case"""
    actionable_advice: str
    restructured_case: str
    conclusion_snapshot: List[str]
    thread_id: str
    metadata: Dict[str, Any]
    usage: Optional[Dict[str, Any]] = None


class LinkCheckResponse(BaseModel):
    """Response for checking Case→TP link status"""
    linked: bool
    thread_id: Optional[str] = None
    message: str
