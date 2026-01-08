"""
Turning Point Candidate Extractor
Uses LLM to extract potential turning point candidates from artifact chunks
"""
import logging
from typing import List, Dict, Any
from services.llm_adapter import get_llm
from services.equalizer import validate_turning_point

logger = logging.getLogger(__name__)

# System prompt for candidate extraction
EXTRACTION_SYSTEM_PROMPT = """You are an expert analyst extracting "Turning Points" from text.

A Turning Point is a key insight, decision point, or pivotal concept that represents a significant change or threshold in understanding.

For each turning point candidate you identify, extract:
- title: A concise name for the turning point
- core_claim: A single atomic sentence describing the key insight
- mechanism_vector: List of mechanisms that drive this turning point
- conditions: Circumstances under which this applies
- signals: Observable indicators that this turning point is relevant
- actions: Potential actions to take based on this insight
- contraindications: When NOT to apply this turning point
- confidence_band: "low", "medium", or "high" based on evidence strength
- centrality_band: "core", "primary", "secondary", or "edge" based on importance

Return valid JSON only."""

EXTRACTION_USER_PROMPT = """Analyze the following text and extract all potential Turning Point candidates.

TEXT:
{text}

Return a JSON object with this structure:
{{
  "candidates": [
    {{
      "title": "string",
      "core_claim": "string (single sentence)",
      "mechanism_vector": ["string"],
      "conditions": ["string"],
      "signals": ["string"],
      "actions": ["string"],
      "contraindications": ["string"],
      "confidence_band": "low|medium|high",
      "centrality_band": "core|primary|secondary|edge"
    }}
  ]
}}

Extract ALL meaningful turning points. Be thorough but focused on significant insights."""


async def extract_candidates_from_text(
    text: str,
    artifact_id: str = None,
    chunk_id: str = None
) -> List[Dict[str, Any]]:
    """
    Extract turning point candidates from text using LLM.
    
    Returns raw candidates (untrusted, not equalized).
    These should NEVER be used for reasoning, ranking, or display
    without passing through the equalizer.
    """
    if not text or not text.strip():
        return []
    
    try:
        llm = get_llm()
        
        prompt = EXTRACTION_USER_PROMPT.format(text=text[:8000])  # Limit text length
        
        result = await llm.extract_json(
            prompt=prompt,
            system_prompt=EXTRACTION_SYSTEM_PROMPT
        )
        
        candidates = result.get("candidates", [])
        
        # Add provenance to each candidate
        processed_candidates = []
        for candidate in candidates:
            candidate["provenance"] = {
                "artifact_id": artifact_id,
                "supporting_chunk_ids": [chunk_id] if chunk_id else [],
                "origin": "pdf"
            }
            candidate["is_trusted"] = False  # Mark as untrusted
            candidate["extraction_source"] = "llm"
            
            # Validate structure (but don't equalize yet)
            errors = validate_turning_point(candidate)
            candidate["validation_errors"] = errors
            candidate["is_valid"] = len(errors) == 0
            
            processed_candidates.append(candidate)
        
        logger.info(f"Extracted {len(processed_candidates)} candidates from text")
        return processed_candidates
        
    except Exception as e:
        logger.error(f"Failed to extract candidates: {str(e)}")
        return []


async def extract_candidates_from_chunks(
    chunks: List[Dict[str, Any]],
    artifact_id: str
) -> List[Dict[str, Any]]:
    """
    Extract candidates from multiple chunks.
    Processes chunks in sequence to manage API rate limits.
    """
    all_candidates = []
    
    for chunk in chunks:
        chunk_id = chunk.get("id")
        text = chunk.get("text", "")
        
        candidates = await extract_candidates_from_text(
            text=text,
            artifact_id=artifact_id,
            chunk_id=chunk_id
        )
        
        all_candidates.extend(candidates)
    
    logger.info(f"Total candidates extracted from {len(chunks)} chunks: {len(all_candidates)}")
    return all_candidates
