"""
Cost calculation service for LLM usage
Token-based pricing with per-model constants
"""
from typing import Dict, Tuple
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)


@dataclass
class ModelPricing:
    """Pricing per 1M tokens in cents"""
    input_cents_per_1m: float
    output_cents_per_1m: float


# Pricing table (cents per 1M tokens)
# Values are approximate and easily swappable
MODEL_PRICING: Dict[str, ModelPricing] = {
    # OpenAI
    "gpt-4o": ModelPricing(250, 1000),           # $2.50/$10 per 1M
    "gpt-4o-mini": ModelPricing(15, 60),          # $0.15/$0.60 per 1M
    "gpt-4-turbo": ModelPricing(1000, 3000),      # $10/$30 per 1M
    "gpt-3.5-turbo": ModelPricing(50, 150),       # $0.50/$1.50 per 1M
    
    # Anthropic
    "claude-sonnet-4-5-20250929": ModelPricing(300, 1500),  # $3/$15 per 1M
    "claude-4-sonnet-20250514": ModelPricing(300, 1500),
    "claude-3-5-sonnet": ModelPricing(300, 1500),
    "claude-haiku-4-5-20251001": ModelPricing(25, 125),     # $0.25/$1.25 per 1M
    "claude-opus-4-5-20251101": ModelPricing(1500, 7500),   # $15/$75 per 1M
    
    # Gemini
    "gemini-2.0-flash": ModelPricing(7.5, 30),    # $0.075/$0.30 per 1M
    "gemini-2.5-pro": ModelPricing(125, 500),     # $1.25/$5.00 per 1M
    "gemini-2.5-flash": ModelPricing(7.5, 30),
    
    # Default fallback
    "default": ModelPricing(100, 400),            # Conservative default
}


def get_model_pricing(model: str) -> ModelPricing:
    """Get pricing for a model, falling back to default"""
    # Try exact match first
    if model in MODEL_PRICING:
        return MODEL_PRICING[model]
    
    # Try partial match (for versioned models)
    model_lower = model.lower()
    for key in MODEL_PRICING:
        if key in model_lower or model_lower in key:
            return MODEL_PRICING[key]
    
    logger.warning(f"No pricing found for model {model}, using default")
    return MODEL_PRICING["default"]


def calculate_cost_cents(
    model: str,
    input_tokens: int,
    output_tokens: int
) -> int:
    """
    Calculate cost in cents for a completion.
    Returns integer cents (rounded up for safety).
    """
    pricing = get_model_pricing(model)
    
    # Calculate cost (cents per 1M tokens → cents)
    input_cost = (input_tokens / 1_000_000) * pricing.input_cents_per_1m
    output_cost = (output_tokens / 1_000_000) * pricing.output_cents_per_1m
    
    total_cents = input_cost + output_cost
    
    # Round up to nearest cent, minimum 1 cent if any tokens used
    if input_tokens > 0 or output_tokens > 0:
        return max(1, int(total_cents + 0.99))
    return 0


def estimate_cost_cents(
    model: str,
    estimated_input_tokens: int,
    estimated_output_tokens: int = 1000,
    safety_margin: float = 1.5
) -> int:
    """
    Estimate cost with safety margin for budget reservation.
    Used before LLM call to reserve budget.
    """
    base_cost = calculate_cost_cents(model, estimated_input_tokens, estimated_output_tokens)
    estimated = int(base_cost * safety_margin)
    
    # Minimum reservation of 1 cent
    return max(1, estimated)


def estimate_tokens_from_text(text: str) -> int:
    """
    Quick token estimate without tiktoken.
    ~4 chars per token is a reasonable approximation.
    """
    return max(1, len(text) // 4)
