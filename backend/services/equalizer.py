"""
Turning Point Equalizer - CRITICAL VALIDATION LAYER

The Equalizer is a non-bypassable equalization layer that:
1. Converts raw input into canonical Turning Point schema
2. Validates structure and bounds
3. Rejects invalid or incomplete promotions

RULE: No Turning Point may exist in canonical storage without equalization.
Promotion = equalize → validate → persist
"""
import logging
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field, asdict
from enum import Enum
from datetime import datetime, timezone
import re

logger = logging.getLogger(__name__)


class ConfidenceBand(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class CentralityBand(str, Enum):
    CORE = "core"
    PRIMARY = "primary"
    SECONDARY = "secondary"
    EDGE = "edge"


class TPOrigin(str, Enum):
    PDF = "pdf"
    NOTEBOOK = "notebook"
    MANUAL = "manual"


@dataclass
class Provenance:
    """Provenance information for a Turning Point"""
    artifact_id: str
    supporting_chunk_ids: List[str] = field(default_factory=list)
    origin: TPOrigin = TPOrigin.PDF


@dataclass
class CanonicalTurningPoint:
    """
    The canonical Turning Point schema.
    All fields are mandatory - empty values must be explicit.
    """
    title: str
    core_claim: str  # Single atomic sentence
    mechanism_vector: List[str] = field(default_factory=list)  # Bounded list
    conditions: List[str] = field(default_factory=list)
    signals: List[str] = field(default_factory=list)
    actions: List[str] = field(default_factory=list)
    contraindications: List[str] = field(default_factory=list)
    confidence_band: ConfidenceBand = ConfidenceBand.LOW
    centrality_band: CentralityBand = CentralityBand.EDGE
    provenance: Optional[Provenance] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for storage"""
        result = {
            "title": self.title,
            "core_claim": self.core_claim,
            "mechanism_vector": self.mechanism_vector,
            "conditions": self.conditions,
            "signals": self.signals,
            "actions": self.actions,
            "contraindications": self.contraindications,
            "confidence_band": self.confidence_band.value,
            "centrality_band": self.centrality_band.value,
        }
        if self.provenance:
            result["provenance"] = {
                "artifact_id": self.provenance.artifact_id,
                "supporting_chunk_ids": self.provenance.supporting_chunk_ids,
                "origin": self.provenance.origin.value
            }
        return result


class EqualizationError(Exception):
    """Raised when equalization fails"""
    def __init__(self, message: str, errors: List[str] = None):
        self.message = message
        self.errors = errors or []
        super().__init__(self.message)


class Equalizer:
    """
    The non-bypassable equalization layer.
    All Turning Points must pass through this layer before storage.
    """
    
    # Bounds for list fields
    MAX_MECHANISM_VECTORS = 10
    MAX_CONDITIONS = 20
    MAX_SIGNALS = 20
    MAX_ACTIONS = 20
    MAX_CONTRAINDICATIONS = 20
    MAX_TITLE_LENGTH = 200
    MAX_CORE_CLAIM_LENGTH = 500
    MAX_LIST_ITEM_LENGTH = 500
    
    def __init__(self):
        self.validation_errors: List[str] = []
    
    def equalize(self, raw_input: Dict[str, Any]) -> CanonicalTurningPoint:
        """
        Main equalization method.
        Converts raw input to canonical schema, validates, and returns.
        Raises EqualizationError if validation fails.
        """
        self.validation_errors = []
        logger.info("Starting equalization process")
        
        # Step 1: Extract and normalize fields
        normalized = self._normalize_input(raw_input)
        
        # Step 2: Validate required fields
        self._validate_required_fields(normalized)
        
        # Step 3: Validate bounds
        self._validate_bounds(normalized)
        
        # Step 4: Validate core claim is atomic
        self._validate_core_claim(normalized.get("core_claim", ""))
        
        # Step 5: Validate enums
        confidence = self._validate_confidence_band(normalized.get("confidence_band"))
        centrality = self._validate_centrality_band(normalized.get("centrality_band"))
        
        # Step 6: Build provenance
        provenance = self._build_provenance(normalized.get("provenance", {}))
        
        # Check for errors
        if self.validation_errors:
            logger.error(f"Equalization failed: {self.validation_errors}")
            raise EqualizationError(
                "Equalization failed. Input does not meet canonical schema requirements.",
                self.validation_errors
            )
        
        # Step 7: Construct canonical turning point
        canonical = CanonicalTurningPoint(
            title=normalized["title"],
            core_claim=normalized["core_claim"],
            mechanism_vector=normalized.get("mechanism_vector", []),
            conditions=normalized.get("conditions", []),
            signals=normalized.get("signals", []),
            actions=normalized.get("actions", []),
            contraindications=normalized.get("contraindications", []),
            confidence_band=confidence,
            centrality_band=centrality,
            provenance=provenance
        )
        
        logger.info(f"Equalization successful: {canonical.title}")
        return canonical
    
    def _normalize_input(self, raw: Dict[str, Any]) -> Dict[str, Any]:
        """Normalize input - trim strings, ensure lists, etc."""
        normalized = {}
        
        # String fields
        for str_field in ["title", "core_claim"]:
            value = raw.get(str_field, "")
            normalized[str_field] = str(value).strip() if value else ""
        
        # List fields
        for list_field in ["mechanism_vector", "conditions", "signals", "actions", "contraindications"]:
            value = raw.get(list_field, [])
            if isinstance(value, str):
                # Handle comma-separated strings
                value = [v.strip() for v in value.split(",") if v.strip()]
            elif isinstance(value, list):
                value = [str(v).strip() for v in value if v]
            else:
                value = []
            normalized[list_field] = value
        
        # Enum fields
        normalized["confidence_band"] = raw.get("confidence_band", "low")
        normalized["centrality_band"] = raw.get("centrality_band", "edge")
        
        # Provenance
        normalized["provenance"] = raw.get("provenance", {})
        
        return normalized
    
    def _validate_required_fields(self, data: Dict[str, Any]) -> None:
        """Validate required fields are present and non-empty"""
        if not data.get("title"):
            self.validation_errors.append("title is required and cannot be empty")
        
        if not data.get("core_claim"):
            self.validation_errors.append("core_claim is required and cannot be empty")
    
    def _validate_bounds(self, data: Dict[str, Any]) -> None:
        """Validate field lengths and list sizes"""
        # Title length
        if len(data.get("title", "")) > self.MAX_TITLE_LENGTH:
            self.validation_errors.append(f"title exceeds maximum length of {self.MAX_TITLE_LENGTH}")
        
        # Core claim length
        if len(data.get("core_claim", "")) > self.MAX_CORE_CLAIM_LENGTH:
            self.validation_errors.append(f"core_claim exceeds maximum length of {self.MAX_CORE_CLAIM_LENGTH}")
        
        # List bounds
        bounds = {
            "mechanism_vector": self.MAX_MECHANISM_VECTORS,
            "conditions": self.MAX_CONDITIONS,
            "signals": self.MAX_SIGNALS,
            "actions": self.MAX_ACTIONS,
            "contraindications": self.MAX_CONTRAINDICATIONS,
        }
        
        for field_name, max_count in bounds.items():
            items = data.get(field_name, [])
            if len(items) > max_count:
                self.validation_errors.append(f"{field_name} exceeds maximum count of {max_count}")
            
            # Check individual item lengths
            for i, item in enumerate(items):
                if len(item) > self.MAX_LIST_ITEM_LENGTH:
                    self.validation_errors.append(
                        f"{field_name}[{i}] exceeds maximum length of {self.MAX_LIST_ITEM_LENGTH}"
                    )
    
    def _validate_core_claim(self, core_claim: str) -> None:
        """Validate core_claim is a single atomic sentence"""
        if not core_claim:
            return
        
        # Check for multiple sentences (rough heuristic)
        sentence_enders = len(re.findall(r'[.!?](?:\s|$)', core_claim))
        if sentence_enders > 1:
            self.validation_errors.append(
                "core_claim must be a single atomic sentence (found multiple sentence endings)"
            )
    
    def _validate_confidence_band(self, value: Any) -> ConfidenceBand:
        """Validate and convert confidence band"""
        if value is None:
            return ConfidenceBand.LOW
        
        try:
            if isinstance(value, ConfidenceBand):
                return value
            return ConfidenceBand(str(value).lower())
        except ValueError:
            self.validation_errors.append(
                f"confidence_band must be one of: {[e.value for e in ConfidenceBand]}"
            )
            return ConfidenceBand.LOW
    
    def _validate_centrality_band(self, value: Any) -> CentralityBand:
        """Validate and convert centrality band"""
        if value is None:
            return CentralityBand.EDGE
        
        try:
            if isinstance(value, CentralityBand):
                return value
            return CentralityBand(str(value).lower())
        except ValueError:
            self.validation_errors.append(
                f"centrality_band must be one of: {[e.value for e in CentralityBand]}"
            )
            return CentralityBand.EDGE
    
    def _build_provenance(self, prov_data: Dict[str, Any]) -> Optional[Provenance]:
        """Build and validate provenance"""
        if not prov_data:
            return None
        
        artifact_id = prov_data.get("artifact_id")
        if not artifact_id:
            # Provenance without artifact_id is allowed but noted
            logger.warning("Provenance provided without artifact_id")
            return None
        
        supporting_chunks = prov_data.get("supporting_chunk_ids", [])
        if isinstance(supporting_chunks, str):
            supporting_chunks = [supporting_chunks]
        
        origin_str = prov_data.get("origin", "manual")
        try:
            origin = TPOrigin(origin_str.lower())
        except ValueError:
            origin = TPOrigin.MANUAL
        
        return Provenance(
            artifact_id=artifact_id,
            supporting_chunk_ids=supporting_chunks,
            origin=origin
        )


# Singleton equalizer instance
_equalizer = Equalizer()


def equalize_turning_point(raw_input: Dict[str, Any]) -> CanonicalTurningPoint:
    """
    Equalize a raw turning point input to canonical form.
    This is the main entry point for the equalization layer.
    """
    return _equalizer.equalize(raw_input)


def validate_turning_point(raw_input: Dict[str, Any]) -> List[str]:
    """
    Validate a turning point without fully equalizing.
    Returns list of validation errors (empty if valid).
    """
    equalizer = Equalizer()
    try:
        equalizer.equalize(raw_input)
        return []
    except EqualizationError as e:
        return e.errors
