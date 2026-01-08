"""
Deterministic Scoring Service for Turning Point Ranking

CRITICAL RULES:
- Only use canonical equalized Turning Points
- Never use tp_candidates for ranking
- Never create new Turning Points during ranking
- Never "invent" links or facts during ranking
- All scoring must be deterministic and auditable
"""
import logging
from typing import List, Dict, Any, Optional, Set, Tuple
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
import re

logger = logging.getLogger(__name__)


@dataclass
class ScoringBreakdown:
    """Detailed scoring breakdown for a single Turning Point"""
    turning_point_id: str
    signal_overlap_score: float = 0.0
    condition_overlap_score: float = 0.0
    mechanism_overlap_score: float = 0.0
    centrality_bias: float = 0.0
    recency_penalty: float = 0.0
    total_score: float = 0.0
    excluded: bool = False
    exclusion_reason: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class RankingTrace:
    """Full audit trail for a ranking operation"""
    engine: str
    timestamp: str
    candidate_pool_size: int
    candidate_ids: List[str]
    scoring_breakdowns: List[Dict[str, Any]]
    exclusions: List[Dict[str, str]]  # {id, reason}
    final_sort_keys: List[str]  # Fields used for deterministic sort
    parameters: Dict[str, Any]  # Engine-specific params
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


# Centrality band weights for scoring
CENTRALITY_WEIGHTS = {
    "core": 1.0,
    "primary": 0.75,
    "secondary": 0.5,
    "edge": 0.25
}

# Confidence band weights
CONFIDENCE_WEIGHTS = {
    "high": 1.0,
    "medium": 0.7,
    "low": 0.4
}


def normalize_text(text: str) -> str:
    """Normalize text for comparison"""
    if not text:
        return ""
    # Lowercase, remove extra whitespace, basic normalization
    text = text.lower().strip()
    text = re.sub(r'\s+', ' ', text)
    return text


def extract_keywords(text: str) -> Set[str]:
    """Extract meaningful keywords from text"""
    if not text:
        return set()
    
    # Normalize and split
    normalized = normalize_text(text)
    words = set(normalized.split())
    
    # Remove common stop words
    stop_words = {
        'the', 'a', 'an', 'is', 'are', 'was', 'were', 'be', 'been', 'being',
        'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could',
        'should', 'may', 'might', 'must', 'shall', 'can', 'need', 'dare',
        'ought', 'used', 'to', 'of', 'in', 'for', 'on', 'with', 'at', 'by',
        'from', 'as', 'into', 'through', 'during', 'before', 'after', 'above',
        'below', 'between', 'under', 'again', 'further', 'then', 'once',
        'and', 'but', 'or', 'nor', 'so', 'yet', 'both', 'either', 'neither',
        'not', 'only', 'own', 'same', 'than', 'too', 'very', 'just', 'also'
    }
    
    return words - stop_words


def calculate_overlap(set1: Set[str], set2: Set[str]) -> float:
    """Calculate Jaccard-like overlap between two sets"""
    if not set1 or not set2:
        return 0.0
    
    intersection = len(set1 & set2)
    union = len(set1 | set2)
    
    if union == 0:
        return 0.0
    
    return intersection / union


def extract_signals_from_case_state(case_state: str) -> Set[str]:
    """
    Extract descriptive signals from case state summary.
    NOTE: This is a simple keyword extraction - no LLM inference.
    """
    return extract_keywords(case_state or "")


def score_signal_overlap(
    case_signals: Set[str],
    tp_signals: List[str]
) -> float:
    """
    Score overlap between case signals and TP signals field.
    """
    if not tp_signals:
        return 0.0
    
    # Combine all TP signals into keywords
    tp_signal_keywords = set()
    for signal in tp_signals:
        tp_signal_keywords.update(extract_keywords(signal))
    
    return calculate_overlap(case_signals, tp_signal_keywords)


def score_condition_overlap(
    case_signals: Set[str],
    tp_conditions: List[str]
) -> float:
    """
    Score overlap between case context and TP conditions field.
    """
    if not tp_conditions:
        return 0.0
    
    # Combine all TP conditions into keywords
    tp_condition_keywords = set()
    for condition in tp_conditions:
        tp_condition_keywords.update(extract_keywords(condition))
    
    return calculate_overlap(case_signals, tp_condition_keywords)


def score_mechanism_overlap(
    case_signals: Set[str],
    tp_mechanisms: List[str]
) -> float:
    """
    Score overlap between case context and TP mechanism_vector field.
    Used as tie-breaker.
    """
    if not tp_mechanisms:
        return 0.0
    
    tp_mechanism_keywords = set()
    for mechanism in tp_mechanisms:
        tp_mechanism_keywords.update(extract_keywords(mechanism))
    
    return calculate_overlap(case_signals, tp_mechanism_keywords)


def get_centrality_bias(centrality_band: str, prefer_core: bool = True) -> float:
    """
    Get centrality bias score.
    For entry selection (Engine A), prefer core/primary.
    """
    weight = CENTRALITY_WEIGHTS.get(centrality_band, 0.25)
    if prefer_core:
        return weight * 0.1  # Small bias
    return weight * 0.05


def score_turning_point(
    tp: Dict[str, Any],
    case_signals: Set[str],
    prefer_core: bool = True,
    recent_tp_ids: Set[str] = None,
    linked_tp_ids: Set[str] = None
) -> ScoringBreakdown:
    """
    Calculate full scoring breakdown for a single Turning Point.
    
    Args:
        tp: The turning point dict with equalized fields
        case_signals: Keywords extracted from case state
        prefer_core: Whether to prefer core/primary TPs (for entry selection)
        recent_tp_ids: Set of recently used TP IDs to penalize
        linked_tp_ids: Set of TP IDs that would create loops
    
    Returns:
        ScoringBreakdown with all scores and potential exclusion
    """
    tp_id = tp.get("id", "")
    recent_tp_ids = recent_tp_ids or set()
    linked_tp_ids = linked_tp_ids or set()
    
    breakdown = ScoringBreakdown(turning_point_id=tp_id)
    
    # Check exclusions first
    if tp_id in recent_tp_ids:
        breakdown.excluded = True
        breakdown.exclusion_reason = "already in recent path"
        return breakdown
    
    if tp_id in linked_tp_ids:
        breakdown.excluded = True
        breakdown.exclusion_reason = "would create loop"
        return breakdown
    
    # Calculate component scores
    breakdown.signal_overlap_score = score_signal_overlap(
        case_signals, 
        tp.get("signals", [])
    )
    
    breakdown.condition_overlap_score = score_condition_overlap(
        case_signals,
        tp.get("conditions", [])
    )
    
    breakdown.mechanism_overlap_score = score_mechanism_overlap(
        case_signals,
        tp.get("mechanism_vector", [])
    )
    
    breakdown.centrality_bias = get_centrality_bias(
        tp.get("centrality_band", "edge"),
        prefer_core=prefer_core
    )
    
    # Calculate total score
    # Weights: signals 40%, conditions 30%, mechanisms 20%, centrality 10%
    breakdown.total_score = (
        breakdown.signal_overlap_score * 0.4 +
        breakdown.condition_overlap_score * 0.3 +
        breakdown.mechanism_overlap_score * 0.2 +
        breakdown.centrality_bias
    )
    
    return breakdown


def rank_turning_points(
    turning_points: List[Dict[str, Any]],
    case_state: str,
    prefer_core: bool = True,
    recent_tp_ids: Set[str] = None,
    linked_tp_ids: Set[str] = None,
    artifact_id: Optional[str] = None
) -> Tuple[List[Dict[str, Any]], RankingTrace]:
    """
    Rank turning points deterministically with full audit trail.
    
    Args:
        turning_points: List of equalized turning point dicts
        case_state: Case state summary text
        prefer_core: Prefer core/primary for entry selection
        recent_tp_ids: Recently used TPs to avoid
        linked_tp_ids: TPs that would create loops
        artifact_id: If provided, filter to this artifact only
    
    Returns:
        Tuple of (ranked TPs, ranking trace)
    """
    recent_tp_ids = recent_tp_ids or set()
    linked_tp_ids = linked_tp_ids or set()
    
    # Extract signals from case state
    case_signals = extract_signals_from_case_state(case_state)
    
    # Filter by artifact if specified
    if artifact_id:
        turning_points = [
            tp for tp in turning_points 
            if tp.get("artifact_id") == artifact_id
        ]
    
    # Track for audit
    candidate_ids = [tp.get("id") for tp in turning_points]
    scoring_breakdowns = []
    exclusions = []
    
    # Score all candidates
    scored_tps = []
    for tp in turning_points:
        breakdown = score_turning_point(
            tp,
            case_signals,
            prefer_core=prefer_core,
            recent_tp_ids=recent_tp_ids,
            linked_tp_ids=linked_tp_ids
        )
        
        scoring_breakdowns.append(breakdown.to_dict())
        
        if breakdown.excluded:
            exclusions.append({
                "id": breakdown.turning_point_id,
                "reason": breakdown.exclusion_reason
            })
        else:
            scored_tps.append((tp, breakdown.total_score))
    
    # Deterministic sort:
    # 1. By total_score descending
    # 2. By id ascending (stable tie-breaker)
    scored_tps.sort(key=lambda x: (-x[1], x[0].get("id", "")))
    
    # Extract just the TPs
    ranked_tps = [tp for tp, score in scored_tps]
    
    # Build ranking trace
    trace = RankingTrace(
        engine="ranking",
        timestamp=datetime.now(timezone.utc).isoformat(),
        candidate_pool_size=len(turning_points),
        candidate_ids=candidate_ids,
        scoring_breakdowns=scoring_breakdowns,
        exclusions=exclusions,
        final_sort_keys=["total_score DESC", "id ASC"],
        parameters={
            "prefer_core": prefer_core,
            "artifact_filter": artifact_id,
            "case_signals_count": len(case_signals),
            "recent_excluded_count": len(recent_tp_ids),
            "link_excluded_count": len(linked_tp_ids)
        }
    )
    
    return ranked_tps, trace


def get_recent_tp_ids_from_events(
    case_events: List[Dict[str, Any]],
    limit: int = 10
) -> Set[str]:
    """
    Extract recently used TP IDs from case events.
    Looks at tp_opened, tp_applied, and suggest_next_generated events.
    """
    recent_ids = set()
    
    # Sort by created_at descending
    sorted_events = sorted(
        case_events,
        key=lambda e: e.get("created_at", ""),
        reverse=True
    )[:limit * 2]  # Get more to filter
    
    for event in sorted_events:
        event_type = event.get("event_type", "")
        event_data = event.get("event_data", {})
        
        if event_type in ["tp_opened", "tp_applied"]:
            tp_id = event_data.get("turning_point_id")
            if tp_id:
                recent_ids.add(tp_id)
        
        if event_type == "suggest_next_generated":
            recommended = event_data.get("recommended_tp_ids", [])
            recent_ids.update(recommended)
        
        if event_type == "initial_tp_suggested":
            primary = event_data.get("primary_turning_point_id")
            secondary = event_data.get("secondary_turning_point_ids", [])
            if primary:
                recent_ids.add(primary)
            recent_ids.update(secondary)
        
        if len(recent_ids) >= limit:
            break
    
    return recent_ids


def get_linked_tp_ids(
    tp_links: List[Dict[str, Any]],
    current_tp_id: str
) -> Set[str]:
    """
    Get TP IDs that would create a cycle if selected.
    Simple direct link check for now.
    """
    linked = set()
    
    for link in tp_links:
        if link.get("from_turning_point_id") == current_tp_id:
            linked.add(link.get("to_turning_point_id"))
        if link.get("to_turning_point_id") == current_tp_id:
            linked.add(link.get("from_turning_point_id"))
    
    return linked
