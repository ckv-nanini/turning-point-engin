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


class TurningPointResponse(BaseModel):
    id: str
    user_id: str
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


# ============ Promotion Schemas ============

class PromotionRequest(BaseModel):
    candidate_id: str


class PromotionResponse(BaseModel):
    success: bool
    turning_point: Optional[TurningPointResponse] = None
    errors: List[str] = []
