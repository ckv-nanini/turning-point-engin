"""
Phase 4B: Expand + Apply services

Expand: On-demand explanation of a single Turning Point using only equalized fields + provenance chunks
Apply: Permission-gated case reasoning (requires Case→TP link via tp_threads)
"""
import json
import logging
from typing import Dict, Any, Optional, List, Tuple
from datetime import datetime, timezone
import uuid

from services.llm_adapter import get_llm
from services.billing import get_billed_llm, BillingService, BudgetExhaustedError
from services.supabase_client import get_admin_client
from config import settings

logger = logging.getLogger(__name__)


# ============ EXPAND SERVICE ============

class ExpandService:
    """
    Generates expanded explanation for a Turning Point.
    
    Rules:
    - Uses ONLY equalized TP fields + provenance chunks
    - Does NOT generate case advice
    - Does NOT mutate CaseState
    - Caches expanded explanation by turning_point_id
    """
    
    def __init__(self, access_token: str):
        self.access_token = access_token
        self.client = get_admin_client()
    
    async def get_cached_expansion(self, tp_id: str) -> Optional[Dict[str, Any]]:
        """
        Check for cached expansion.
        Expansion is cached in turning_points.provenance.expanded_explanation
        to avoid schema changes.
        """
        try:
            result = self.client.table("turning_points")\
                .select("provenance")\
                .eq("id", tp_id)\
                .single()\
                .execute()
            
            if result.data:
                provenance = result.data.get("provenance") or {}
                if isinstance(provenance, dict) and provenance.get("expanded_explanation"):
                    return provenance["expanded_explanation"]
            return None
        except Exception:
            return None
    
    async def cache_expansion(self, tp_id: str, expansion: Dict[str, Any]) -> None:
        """
        Cache expansion in turning_points.provenance.expanded_explanation.
        Preserves existing provenance data.
        """
        try:
            # Get current provenance
            current = self.client.table("turning_points")\
                .select("provenance")\
                .eq("id", tp_id)\
                .single()\
                .execute()
            
            provenance = (current.data or {}).get("provenance") or {}
            if not isinstance(provenance, dict):
                provenance = {}
            
            # Add expansion to provenance
            provenance["expanded_explanation"] = expansion
            
            self.client.table("turning_points")\
                .update({
                    "provenance": provenance,
                    "updated_at": datetime.now(timezone.utc).isoformat()
                })\
                .eq("id", tp_id)\
                .execute()
        except Exception as e:
            logger.warning(f"Failed to cache expansion for {tp_id}: {e}")
    
    async def get_provenance_chunks(self, tp: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Fetch provenance chunks for the turning point"""
        chunks = []
        
        provenance = tp.get("provenance") or {}
        chunk_ids = provenance.get("supporting_chunk_ids", [])
        artifact_id = tp.get("artifact_id") or provenance.get("artifact_id")
        
        if not chunk_ids and artifact_id:
            # Fallback: get first few chunks from artifact
            result = self.client.table("artifact_chunks")\
                .select("id, chunk_index, text")\
                .eq("artifact_id", artifact_id)\
                .order("chunk_index")\
                .limit(5)\
                .execute()
            chunks = result.data or []
        elif chunk_ids:
            # Fetch specific chunks
            result = self.client.table("artifact_chunks")\
                .select("id, chunk_index, text")\
                .in_("id", chunk_ids)\
                .execute()
            chunks = result.data or []
        
        return chunks
    
    async def expand(
        self, 
        tp_id: str, 
        user_id: str,
        case_id: Optional[str] = None,
        force_refresh: bool = False
    ) -> Dict[str, Any]:
        """
        Generate expanded explanation for a Turning Point.
        
        Returns:
            Dict with: explanation, key_insights, provenance_summary, metadata
        """
        # Get turning point
        tp_result = self.client.table("turning_points")\
            .select("*")\
            .eq("id", tp_id)\
            .eq("user_id", user_id)\
            .single()\
            .execute()
        
        if not tp_result.data:
            raise ValueError("Turning point not found")
        
        tp = tp_result.data
        
        # Check cache (unless force refresh)
        if not force_refresh:
            cached = await self.get_cached_expansion(tp_id)
            if cached:
                logger.info(f"Returning cached expansion for {tp_id}")
                return {**cached, "cached": True}
        
        # Get provenance chunks
        chunks = await self.get_provenance_chunks(tp)
        chunk_texts = [c.get("text", "") for c in chunks]
        chunk_ids = [c.get("id") for c in chunks]
        
        # Build prompt from equalized fields ONLY
        prompt = self._build_expand_prompt(tp, chunk_texts)
        
        # Use billing if case context provided, otherwise direct LLM
        if case_id:
            try:
                billed_llm = get_billed_llm(self.access_token, case_id)
                response_text, usage = await billed_llm.complete_with_billing(
                    messages=[
                        {"role": "system", "content": self._get_expand_system_prompt()},
                        {"role": "user", "content": prompt}
                    ],
                    action="tp_expand"
                )
            except BudgetExhaustedError as e:
                raise ValueError(f"Budget exhausted: {e.message}")
        else:
            # Direct LLM call (no billing for demo/preview)
            llm = get_llm()
            response_text = await llm.complete([
                {"role": "system", "content": self._get_expand_system_prompt()},
                {"role": "user", "content": prompt}
            ])
            usage = None
        
        # Parse response
        try:
            expansion = json.loads(response_text)
        except json.JSONDecodeError:
            # Fallback: wrap as simple explanation
            expansion = {
                "explanation": response_text,
                "key_insights": [],
                "provenance_summary": "Based on source material"
            }
        
        # Add metadata
        result = {
            "explanation": expansion.get("explanation", ""),
            "key_insights": expansion.get("key_insights", []),
            "provenance_summary": expansion.get("provenance_summary", ""),
            "metadata": {
                "turning_point_id": tp_id,
                "artifact_id": tp.get("artifact_id"),
                "chunk_ids": chunk_ids,
                "generated_at": datetime.now(timezone.utc).isoformat()
            },
            "cached": False
        }
        
        if usage:
            result["usage"] = usage
        
        # Cache the expansion
        await self.cache_expansion(tp_id, {
            "explanation": result["explanation"],
            "key_insights": result["key_insights"],
            "provenance_summary": result["provenance_summary"],
            "metadata": result["metadata"]
        })
        
        return result
    
    def _get_expand_system_prompt(self) -> str:
        return """You are an expert analyst explaining Turning Points.

Your task is to provide an expanded explanation of a Turning Point based ONLY on:
1. The equalized TP fields provided
2. The source text from provenance chunks

CRITICAL RULES:
- Do NOT generate case-specific advice
- Do NOT suggest actions for any particular situation
- Do NOT make claims beyond the provided provenance
- ONLY explain what the Turning Point means and why it matters

Respond with JSON:
{
  "explanation": "A clear 2-3 paragraph explanation of this Turning Point",
  "key_insights": ["Insight 1", "Insight 2", "Insight 3"],
  "provenance_summary": "Brief description of source evidence"
}"""

    def _build_expand_prompt(self, tp: Dict[str, Any], chunk_texts: List[str]) -> str:
        chunks_section = ""
        if chunk_texts:
            chunks_section = "\n\n## Source Material (Provenance)\n" + "\n---\n".join(chunk_texts[:3])
        
        return f"""Explain this Turning Point:

## Equalized TP Fields

**Title**: {tp.get('title', 'Untitled')}
**Confidence**: {tp.get('confidence_band', 'low')}
**Centrality**: {tp.get('centrality_band', 'edge')}

**Core Claim**: {tp.get('core_claim', '')}

**Mechanism Vector**: {', '.join(tp.get('mechanism_vector', []))}

**Conditions**: {', '.join(tp.get('conditions', []))}

**Signals**: {', '.join(tp.get('signals', []))}

**Actions**: {', '.join(tp.get('actions', []))}

**Contraindications**: {', '.join(tp.get('contraindications', []))}
{chunks_section}

Generate an expanded explanation based ONLY on the above information."""


# ============ APPLY SERVICE ============

class ApplyService:
    """
    Permission-gated Apply reasoning for a Case + Turning Point.
    
    Rules:
    - Apply ONLY allowed if Case→TP link exists (via tp_threads)
    - If not linked: return 403
    - Updates: tp_threads, case_events, CaseState summary
    """
    
    def __init__(self, access_token: str):
        self.access_token = access_token
        self.client = get_admin_client()
    
    async def check_link_exists(self, case_id: str, tp_id: str, user_id: str) -> Optional[str]:
        """
        Check if Case→TP link exists.
        Returns thread_id if exists, None otherwise.
        """
        result = self.client.table("tp_threads")\
            .select("id")\
            .eq("case_id", case_id)\
            .eq("turning_point_id", tp_id)\
            .eq("user_id", user_id)\
            .single()\
            .execute()
        
        if result.data:
            return result.data.get("id")
        return None
    
    async def apply(
        self,
        case_id: str,
        tp_id: str,
        artifact_id: str,
        user_text: str,
        user_id: str
    ) -> Dict[str, Any]:
        """
        Apply a Turning Point to a Case.
        
        Permission gate: MUST have Case→TP link via tp_threads.
        
        Returns:
            Dict with: actionable_advice, restructured_case, conclusion_snapshot, thread_id
        """
        # Permission check: link must exist
        thread_id = await self.check_link_exists(case_id, tp_id, user_id)
        if not thread_id:
            raise PermissionError("Case must be linked to this Turning Point before Apply. Use Case Token to create link.")
        
        # Get turning point
        tp_result = self.client.table("turning_points")\
            .select("*")\
            .eq("id", tp_id)\
            .eq("user_id", user_id)\
            .single()\
            .execute()
        
        if not tp_result.data:
            raise ValueError("Turning point not found")
        
        tp = tp_result.data
        
        # Get case current state
        case_result = self.client.table("cases")\
            .select("*")\
            .eq("id", case_id)\
            .eq("user_id", user_id)\
            .single()\
            .execute()
        
        if not case_result.data:
            raise ValueError("Case not found")
        
        case = case_result.data
        
        # Get provenance chunks
        chunks = await self._get_provenance_chunks(tp, artifact_id)
        chunk_ids = [c.get("id") for c in chunks]
        
        # Build Apply prompt
        prompt = self._build_apply_prompt(tp, case, user_text, chunks)
        
        # Execute with billing
        try:
            billed_llm = get_billed_llm(self.access_token, case_id)
            response_text, usage = await billed_llm.complete_with_billing(
                messages=[
                    {"role": "system", "content": self._get_apply_system_prompt()},
                    {"role": "user", "content": prompt}
                ],
                action="tp_apply"
            )
        except BudgetExhaustedError as e:
            raise ValueError(f"Budget exhausted: {e.message}")
        
        # Parse response
        try:
            apply_result = json.loads(response_text)
        except json.JSONDecodeError:
            apply_result = {
                "actionable_advice": response_text[:500],
                "restructured_case": case.get("state_summary", ""),
                "conclusion_snapshot": ["Apply completed"]
            }
        
        now = datetime.now(timezone.utc).isoformat()
        
        # Update tp_threads with conclusions
        conclusions_structured = {
            "actionable_advice": apply_result.get("actionable_advice", ""),
            "conclusion_snapshot": apply_result.get("conclusion_snapshot", []),
            "user_input": user_text,
            "applied_at": now,
            "chunk_ids": chunk_ids
        }
        
        self.client.table("tp_threads")\
            .update({
                "conclusions": apply_result.get("actionable_advice", ""),
                "conclusions_structured": conclusions_structured,
                "updated_at": now
            })\
            .eq("id", thread_id)\
            .execute()
        
        # Update case state_summary
        new_summary = apply_result.get("restructured_case", case.get("state_summary", ""))
        self.client.table("cases")\
            .update({
                "state_summary": new_summary,
                "updated_at": now
            })\
            .eq("id", case_id)\
            .execute()
        
        # Log case events
        events = [
            {
                "id": str(uuid.uuid4()),
                "case_id": case_id,
                "user_id": user_id,
                "event_type": "tp_applied",
                "event_data": {
                    "turning_point_id": tp_id,
                    "thread_id": thread_id,
                    "artifact_id": artifact_id,
                    "user_text_length": len(user_text)
                },
                "reference_id": thread_id,
                "created_at": now
            },
            {
                "id": str(uuid.uuid4()),
                "case_id": case_id,
                "user_id": user_id,
                "event_type": "case_state_updated",
                "event_data": {
                    "trigger": "apply",
                    "turning_point_id": tp_id
                },
                "reference_id": case_id,
                "created_at": now
            }
        ]
        self.client.table("case_events").insert(events).execute()
        
        return {
            "actionable_advice": apply_result.get("actionable_advice", ""),
            "restructured_case": new_summary,
            "conclusion_snapshot": apply_result.get("conclusion_snapshot", []),
            "thread_id": thread_id,
            "metadata": {
                "artifact_id": artifact_id,
                "chunk_ids": chunk_ids,
                "applied_at": now
            },
            "usage": usage
        }
    
    async def _get_provenance_chunks(self, tp: Dict[str, Any], artifact_id: str) -> List[Dict[str, Any]]:
        """Fetch provenance chunks"""
        provenance = tp.get("provenance") or {}
        chunk_ids = provenance.get("supporting_chunk_ids", [])
        
        if chunk_ids:
            result = self.client.table("artifact_chunks")\
                .select("id, chunk_index, text")\
                .in_("id", chunk_ids)\
                .execute()
            return result.data or []
        elif artifact_id:
            result = self.client.table("artifact_chunks")\
                .select("id, chunk_index, text")\
                .eq("artifact_id", artifact_id)\
                .order("chunk_index")\
                .limit(3)\
                .execute()
            return result.data or []
        
        return []
    
    def _get_apply_system_prompt(self) -> str:
        return """You are an expert analyst applying Turning Points to specific cases.

Your task is to:
1. Generate actionable advice based on the Turning Point applied to the case context
2. Restructure/update the case summary to reflect this application
3. Provide a conclusion snapshot (1-3 key bullets)

CRITICAL RULES:
- Base advice ONLY on the Turning Point's equalized fields and provenance
- Do NOT invent facts beyond the source material
- Keep advice actionable and specific to the user's context
- Update case summary concisely

Respond with JSON:
{
  "actionable_advice": "Specific, actionable advice (2-3 sentences)",
  "restructured_case": "Updated concise case summary incorporating this application",
  "conclusion_snapshot": ["Key takeaway 1", "Key takeaway 2", "Key takeaway 3"]
}"""

    def _build_apply_prompt(
        self, 
        tp: Dict[str, Any], 
        case: Dict[str, Any], 
        user_text: str,
        chunks: List[Dict[str, Any]]
    ) -> str:
        chunk_texts = [c.get("text", "") for c in chunks[:3]]
        chunks_section = ""
        if chunk_texts:
            chunks_section = "\n\n## Source Evidence\n" + "\n---\n".join(chunk_texts)
        
        return f"""Apply this Turning Point to the case:

## Turning Point
**Title**: {tp.get('title', 'Untitled')}
**Core Claim**: {tp.get('core_claim', '')}
**Mechanism**: {', '.join(tp.get('mechanism_vector', []))}
**Conditions**: {', '.join(tp.get('conditions', []))}
**Signals**: {', '.join(tp.get('signals', []))}
**Actions**: {', '.join(tp.get('actions', []))}
**Contraindications**: {', '.join(tp.get('contraindications', []))}

## Current Case State
**Case Name**: {case.get('name', 'Unnamed')}
**Current Summary**: {case.get('state_summary', 'No summary yet')}

## User Context
{user_text}
{chunks_section}

Generate actionable advice, updated case summary, and key conclusions."""


# Factory functions
def get_expand_service(access_token: str) -> ExpandService:
    return ExpandService(access_token)

def get_apply_service(access_token: str) -> ApplyService:
    return ApplyService(access_token)
