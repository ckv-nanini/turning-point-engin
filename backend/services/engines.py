"""
Reasoning Engines Service

ENGINE A - Initial Turning Point Selector (Entry Engine)
ENGINE B - Suggest-Next TP Engine (Convergence)

CRITICAL RULES:
✅ Only canonical equalized Turning Points may be used for ranking
❌ Never use tp_candidates for ranking
❌ Never create new Turning Points during ranking
❌ Never "invent" links or facts during ranking
"""
import logging
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
import uuid

from services.scoring import (
    rank_turning_points,
    get_recent_tp_ids_from_events,
    get_linked_tp_ids,
    extract_signals_from_case_state,
    RankingTrace
)
from services.supabase_client import get_admin_client
from config import settings

logger = logging.getLogger(__name__)


@dataclass
class InitialTPResult:
    """Result from Initial TP Selector engine"""
    primary_turning_point_id: Optional[str]
    secondary_turning_point_ids: List[str]
    explanations: List[str]
    ranking_trace: Dict[str, Any]
    engine_run_id: str


@dataclass 
class SuggestNextRecommendation:
    """Single recommendation from Suggest-Next engine"""
    turning_point_id: str
    why_now: str
    what_it_narrows: str
    first_question: str


@dataclass
class SuggestNextResult:
    """Result from Suggest-Next TP engine"""
    recommendations: List[SuggestNextRecommendation]
    excluded_ids: List[str]
    ranking_trace: Dict[str, Any]
    engine_run_id: str


def generate_explanation(tp: Dict[str, Any], rank: int, case_signals: set) -> str:
    """
    Generate a single-sentence explanation for why this TP was selected.
    No medical claims, no new facts - just describe the match.
    """
    title = tp.get("title", "This turning point")
    signals = tp.get("signals", [])
    conditions = tp.get("conditions", [])
    
    # Find matching elements
    signal_keywords = set()
    for s in signals:
        signal_keywords.update(s.lower().split())
    
    overlap = case_signals & signal_keywords
    
    if overlap and len(overlap) > 0:
        sample = list(overlap)[:2]
        return f"{title} relates to themes present in your case context."
    elif conditions:
        return f"{title} addresses conditions that may be relevant to explore."
    else:
        return f"{title} is suggested based on its relevance to this artifact."


def generate_why_now(tp: Dict[str, Any], case_signals: set, current_tp: Dict[str, Any] = None) -> str:
    """
    Generate 1-2 sentence explanation for why this TP should be considered now.
    """
    title = tp.get("title", "This turning point")
    core_claim = tp.get("core_claim", "")
    
    if current_tp:
        current_title = current_tp.get("title", "the current turning point")
        return f"After exploring {current_title}, {title} offers a related perspective that may help narrow your focus."
    
    return f"{title} addresses key themes identified in your case context and may provide valuable framing."


def generate_what_it_narrows(tp: Dict[str, Any]) -> str:
    """
    Generate 1 sentence about what this TP helps narrow down.
    """
    conditions = tp.get("conditions", [])
    mechanisms = tp.get("mechanism_vector", [])
    
    if conditions:
        return f"This narrows focus to situations where: {conditions[0][:100]}."
    elif mechanisms:
        return f"This clarifies the mechanism: {mechanisms[0][:100]}."
    else:
        return "This provides a specific frame for analysis."


def generate_first_question(tp: Dict[str, Any]) -> str:
    """
    Generate a single opening question based on the TP's conditions/signals.
    """
    conditions = tp.get("conditions", [])
    signals = tp.get("signals", [])
    title = tp.get("title", "this concept")
    
    if conditions and len(conditions) > 0:
        condition = conditions[0]
        return f"Does the situation involve {condition.lower().rstrip('.')}?"
    elif signals and len(signals) > 0:
        signal = signals[0]
        return f"Have you observed {signal.lower().rstrip('.')}?"
    else:
        return f"How might {title.lower()} apply to your specific situation?"


class ReasoningEngines:
    """
    Reasoning engines for Turning Point selection and navigation.
    """
    
    def __init__(self, user_id: str):
        self.user_id = user_id
        self.client = get_admin_client()
    
    def _get_case(self, case_id: str) -> Optional[Dict[str, Any]]:
        """Get case with ownership verification"""
        result = self.client.table("cases")\
            .select("*")\
            .eq("id", case_id)\
            .eq("user_id", self.user_id)\
            .single()\
            .execute()
        return result.data
    
    def _get_artifact(self, artifact_id: str) -> Optional[Dict[str, Any]]:
        """Get artifact with ownership verification"""
        result = self.client.table("artifacts")\
            .select("*")\
            .eq("id", artifact_id)\
            .eq("user_id", self.user_id)\
            .single()\
            .execute()
        return result.data
    
    def _get_equalized_tps(
        self, 
        artifact_id: Optional[str] = None,
        exclude_ids: List[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Get ONLY canonical equalized turning points.
        NEVER queries tp_candidates.
        """
        query = self.client.table("turning_points")\
            .select("*")\
            .eq("user_id", self.user_id)
        
        if artifact_id:
            query = query.eq("artifact_id", artifact_id)
        
        if exclude_ids:
            query = query.not_.in_("id", exclude_ids)
        
        result = query.execute()
        return result.data or []
    
    def _get_case_events(self, case_id: str, limit: int = 20) -> List[Dict[str, Any]]:
        """Get recent case events for path tracking"""
        result = self.client.table("case_events")\
            .select("*")\
            .eq("case_id", case_id)\
            .order("created_at", desc=True)\
            .limit(limit)\
            .execute()
        return result.data or []
    
    def _get_tp_links(self, tp_id: str) -> List[Dict[str, Any]]:
        """Get TP links for cycle avoidance"""
        result = self.client.table("tp_links")\
            .select("*")\
            .eq("user_id", self.user_id)\
            .or_(f"from_turning_point_id.eq.{tp_id},to_turning_point_id.eq.{tp_id}")\
            .execute()
        return result.data or []
    
    def _get_tp_thread(self, case_id: str, tp_id: str) -> Optional[Dict[str, Any]]:
        """Get TP thread for conclusions"""
        result = self.client.table("tp_threads")\
            .select("*")\
            .eq("case_id", case_id)\
            .eq("turning_point_id", tp_id)\
            .single()\
            .execute()
        return result.data
    
    def _store_engine_run(
        self,
        case_id: str,
        artifact_id: str,
        engine: str,
        input_data: Dict[str, Any],
        output_data: Dict[str, Any],
        ranking_trace: Dict[str, Any]
    ) -> str:
        """Store engine run for audit trail"""
        run_id = str(uuid.uuid4())
        
        self.client.table("engine_runs").insert({
            "id": run_id,
            "case_id": case_id,
            "artifact_id": artifact_id,
            "engine": engine,
            "input": input_data,
            "output": output_data,
            "ranking_trace": ranking_trace,
            "created_at": datetime.now(timezone.utc).isoformat()
        }).execute()
        
        return run_id
    
    def _log_case_event(
        self,
        case_id: str,
        event_type: str,
        event_data: Dict[str, Any],
        reference_id: Optional[str] = None
    ):
        """Log append-only case event"""
        self.client.table("case_events").insert({
            "id": str(uuid.uuid4()),
            "case_id": case_id,
            "user_id": self.user_id,
            "event_type": event_type,
            "event_data": event_data,
            "reference_id": reference_id,
            "created_at": datetime.now(timezone.utc).isoformat()
        }).execute()
    
    def _update_active_artifact(self, case_id: str, artifact_id: str):
        """Update case's active artifact"""
        self.client.table("cases")\
            .update({
                "active_artifact_id": artifact_id,
                "updated_at": datetime.now(timezone.utc).isoformat()
            })\
            .eq("id", case_id)\
            .execute()
    
    async def initial_tp_selector(
        self,
        case_id: str,
        artifact_id: str
    ) -> InitialTPResult:
        """
        ENGINE A - Initial Turning Point Selector
        
        Suggests where to start within an artifact's equalized Turning Points.
        
        Constraints:
        - Runs once per source switch or case creation
        - Must not mutate CaseState (except optionally setting active_artifact_id)
        - Must not create links or generate advice
        - Deterministic ordering required
        """
        logger.info(f"Running Initial TP Selector for case={case_id}, artifact={artifact_id}")
        
        # Get case
        case = self._get_case(case_id)
        if not case:
            raise ValueError(f"Case not found: {case_id}")
        
        # Get artifact
        artifact = self._get_artifact(artifact_id)
        if not artifact:
            raise ValueError(f"Artifact not found: {artifact_id}")
        
        # Get ONLY equalized TPs for this artifact (never tp_candidates)
        turning_points = self._get_equalized_tps(artifact_id=artifact_id)
        
        if not turning_points:
            # No TPs for this artifact yet
            empty_trace = RankingTrace(
                engine="initial_tp",
                timestamp=datetime.now(timezone.utc).isoformat(),
                candidate_pool_size=0,
                candidate_ids=[],
                scoring_breakdowns=[],
                exclusions=[],
                final_sort_keys=["total_score DESC", "id ASC"],
                parameters={"artifact_id": artifact_id, "case_id": case_id}
            )
            
            run_id = self._store_engine_run(
                case_id=case_id,
                artifact_id=artifact_id,
                engine="initial_tp",
                input_data={"case_id": case_id, "artifact_id": artifact_id},
                output_data={"primary": None, "secondary": [], "explanations": []},
                ranking_trace=empty_trace.to_dict()
            )
            
            return InitialTPResult(
                primary_turning_point_id=None,
                secondary_turning_point_ids=[],
                explanations=["No turning points found for this artifact."],
                ranking_trace=empty_trace.to_dict(),
                engine_run_id=run_id
            )
        
        # Get case state for scoring
        case_state = case.get("state_summary", "") or ""
        case_signals = extract_signals_from_case_state(case_state)
        
        # Rank TPs - prefer core/primary for entry selection
        ranked_tps, trace = rank_turning_points(
            turning_points=turning_points,
            case_state=case_state,
            prefer_core=True,
            artifact_id=artifact_id
        )
        
        # Update trace engine name
        trace.engine = "initial_tp"
        trace.parameters["case_id"] = case_id
        
        # Select primary and secondary (max 2)
        primary_tp = ranked_tps[0] if ranked_tps else None
        secondary_tps = ranked_tps[1:3] if len(ranked_tps) > 1 else []
        
        # Generate explanations
        explanations = []
        if primary_tp:
            explanations.append(generate_explanation(primary_tp, 0, case_signals))
        for i, tp in enumerate(secondary_tps):
            explanations.append(generate_explanation(tp, i + 1, case_signals))
        
        # Build output
        output_data = {
            "primary_turning_point_id": primary_tp.get("id") if primary_tp else None,
            "secondary_turning_point_ids": [tp.get("id") for tp in secondary_tps],
            "explanations": explanations
        }
        
        # Store engine run
        run_id = self._store_engine_run(
            case_id=case_id,
            artifact_id=artifact_id,
            engine="initial_tp",
            input_data={"case_id": case_id, "artifact_id": artifact_id},
            output_data=output_data,
            ranking_trace=trace.to_dict()
        )
        
        # Update active artifact on case
        self._update_active_artifact(case_id, artifact_id)
        
        # Log case event
        self._log_case_event(
            case_id=case_id,
            event_type="initial_tp_suggested",
            event_data={
                "artifact_id": artifact_id,
                "primary_turning_point_id": output_data["primary_turning_point_id"],
                "secondary_turning_point_ids": output_data["secondary_turning_point_ids"],
                "engine_run_id": run_id
            },
            reference_id=run_id
        )
        
        logger.info(f"Initial TP Selector complete: primary={output_data['primary_turning_point_id']}")
        
        return InitialTPResult(
            primary_turning_point_id=output_data["primary_turning_point_id"],
            secondary_turning_point_ids=output_data["secondary_turning_point_ids"],
            explanations=explanations,
            ranking_trace=trace.to_dict(),
            engine_run_id=run_id
        )
    
    async def suggest_next_tp(
        self,
        case_id: str,
        artifact_id: str,
        current_turning_point_id: str,
        scope: str = "active"  # "active" | "global"
    ) -> SuggestNextResult:
        """
        ENGINE B - Suggest-Next TP Engine (Convergence)
        
        Suggests next TPs to consider based on probability convergence.
        
        Constraints:
        - Do not invent new Turning Points
        - Do not use tp_candidates
        - Must avoid suggesting same TP in recent path
        - Must avoid loops via tp_links
        - Deterministic ordering required
        """
        logger.info(
            f"Running Suggest-Next for case={case_id}, artifact={artifact_id}, "
            f"current_tp={current_turning_point_id}, scope={scope}"
        )
        
        # Get case
        case = self._get_case(case_id)
        if not case:
            raise ValueError(f"Case not found: {case_id}")
        
        # Get current TP
        current_tp_result = self.client.table("turning_points")\
            .select("*")\
            .eq("id", current_turning_point_id)\
            .eq("user_id", self.user_id)\
            .single()\
            .execute()
        
        current_tp = current_tp_result.data
        if not current_tp:
            raise ValueError(f"Current turning point not found: {current_turning_point_id}")
        
        # Get case events for recent path
        case_events = self._get_case_events(case_id, limit=20)
        recent_tp_ids = get_recent_tp_ids_from_events(case_events)
        recent_tp_ids.add(current_turning_point_id)  # Always exclude current
        
        # Get TP links for cycle avoidance
        tp_links = self._get_tp_links(current_turning_point_id)
        linked_tp_ids = get_linked_tp_ids(tp_links, current_turning_point_id)
        
        # Get thread conclusions if exists
        thread = self._get_tp_thread(case_id, current_turning_point_id)
        
        # Get candidate TPs (ONLY equalized, never tp_candidates)
        filter_artifact = artifact_id if scope == "active" else None
        turning_points = self._get_equalized_tps(
            artifact_id=filter_artifact,
            exclude_ids=[current_turning_point_id]
        )
        
        if not turning_points:
            empty_trace = RankingTrace(
                engine="suggest_next",
                timestamp=datetime.now(timezone.utc).isoformat(),
                candidate_pool_size=0,
                candidate_ids=[],
                scoring_breakdowns=[],
                exclusions=[],
                final_sort_keys=["total_score DESC", "id ASC"],
                parameters={
                    "case_id": case_id,
                    "artifact_id": artifact_id,
                    "current_tp_id": current_turning_point_id,
                    "scope": scope
                }
            )
            
            run_id = self._store_engine_run(
                case_id=case_id,
                artifact_id=artifact_id,
                engine="suggest_next",
                input_data={
                    "case_id": case_id,
                    "artifact_id": artifact_id,
                    "current_turning_point_id": current_turning_point_id,
                    "scope": scope
                },
                output_data={"recommendations": [], "excluded_ids": []},
                ranking_trace=empty_trace.to_dict()
            )
            
            return SuggestNextResult(
                recommendations=[],
                excluded_ids=list(recent_tp_ids | linked_tp_ids),
                ranking_trace=empty_trace.to_dict(),
                engine_run_id=run_id
            )
        
        # Build enriched case state (include current TP context and thread conclusions)
        case_state = case.get("state_summary", "") or ""
        if current_tp.get("core_claim"):
            case_state += f" Current focus: {current_tp['core_claim']}"
        if thread and thread.get("conclusions"):
            case_state += f" Current conclusions: {thread['conclusions']}"
        
        case_signals = extract_signals_from_case_state(case_state)
        
        # Rank TPs
        ranked_tps, trace = rank_turning_points(
            turning_points=turning_points,
            case_state=case_state,
            prefer_core=False,  # Don't bias toward core for suggest-next
            recent_tp_ids=recent_tp_ids,
            linked_tp_ids=linked_tp_ids,
            artifact_id=filter_artifact
        )
        
        # Update trace
        trace.engine = "suggest_next"
        trace.parameters.update({
            "case_id": case_id,
            "artifact_id": artifact_id,
            "current_tp_id": current_turning_point_id,
            "scope": scope
        })
        
        # Take top 3 recommendations
        top_tps = ranked_tps[:3]
        
        # Generate recommendation details
        recommendations = []
        for tp in top_tps:
            rec = SuggestNextRecommendation(
                turning_point_id=tp.get("id"),
                why_now=generate_why_now(tp, case_signals, current_tp),
                what_it_narrows=generate_what_it_narrows(tp),
                first_question=generate_first_question(tp)
            )
            recommendations.append(rec)
        
        # Build excluded IDs list
        excluded_ids = list(recent_tp_ids | linked_tp_ids)
        
        # Build output
        output_data = {
            "recommendations": [asdict(r) for r in recommendations],
            "excluded_ids": excluded_ids
        }
        
        # Store engine run
        run_id = self._store_engine_run(
            case_id=case_id,
            artifact_id=artifact_id,
            engine="suggest_next",
            input_data={
                "case_id": case_id,
                "artifact_id": artifact_id,
                "current_turning_point_id": current_turning_point_id,
                "scope": scope
            },
            output_data=output_data,
            ranking_trace=trace.to_dict()
        )
        
        # Log case event
        self._log_case_event(
            case_id=case_id,
            event_type="suggest_next_generated",
            event_data={
                "artifact_id": artifact_id,
                "current_turning_point_id": current_turning_point_id,
                "scope": scope,
                "recommended_tp_ids": [r.turning_point_id for r in recommendations],
                "engine_run_id": run_id
            },
            reference_id=run_id
        )
        
        logger.info(f"Suggest-Next complete: {len(recommendations)} recommendations")
        
        return SuggestNextResult(
            recommendations=recommendations,
            excluded_ids=excluded_ids,
            ranking_trace=trace.to_dict(),
            engine_run_id=run_id
        )


def get_reasoning_engines(user_id: str) -> ReasoningEngines:
    """Factory function to create reasoning engines instance"""
    return ReasoningEngines(user_id)
