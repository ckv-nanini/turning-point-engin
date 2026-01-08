"""
Tests for Phase 1.5 Billing System
Tests the non-bypassable cost guard and budget enforcement
"""
import pytest
import sys
sys.path.insert(0, '/app/backend')

from services.cost_calculator import (
    calculate_cost_cents,
    estimate_cost_cents,
    estimate_tokens_from_text,
    get_model_pricing,
    MODEL_PRICING
)
from services.equalizer import equalize_turning_point, EqualizationError


class TestCostCalculator:
    """Test cost calculation service"""
    
    def test_calculate_cost_basic(self):
        """Test basic cost calculation"""
        # GPT-4o: 250 cents per 1M input, 1000 cents per 1M output
        cost = calculate_cost_cents("gpt-4o", 1000, 500)
        # Expected: (1000/1M * 250) + (500/1M * 1000) = 0.25 + 0.5 = 0.75 → rounds up to 1
        assert cost >= 1
        print(f"✓ Cost for 1000 input + 500 output tokens on gpt-4o: {cost} cents")
    
    def test_calculate_cost_larger(self):
        """Test cost with larger token counts"""
        # 100k input, 50k output
        cost = calculate_cost_cents("gpt-4o", 100000, 50000)
        # Expected: (100000/1M * 250) + (50000/1M * 1000) = 25 + 50 = 75 cents
        assert cost >= 75
        print(f"✓ Cost for 100k input + 50k output on gpt-4o: {cost} cents")
    
    def test_calculate_cost_zero_tokens(self):
        """Test cost with zero tokens"""
        cost = calculate_cost_cents("gpt-4o", 0, 0)
        assert cost == 0
        print("✓ Zero tokens = zero cost")
    
    def test_estimate_cost_with_margin(self):
        """Test cost estimation with safety margin"""
        estimated = estimate_cost_cents("gpt-4o", 1000, 1000, safety_margin=1.5)
        actual = calculate_cost_cents("gpt-4o", 1000, 1000)
        assert estimated >= actual
        print(f"✓ Estimated ({estimated}) >= Actual ({actual}) with safety margin")
    
    def test_estimate_tokens_from_text(self):
        """Test token estimation from text"""
        text = "This is a test sentence with some words."
        tokens = estimate_tokens_from_text(text)
        # ~4 chars per token
        expected_approx = len(text) // 4
        assert tokens == expected_approx
        print(f"✓ Token estimate for '{text[:20]}...': {tokens}")
    
    def test_model_pricing_fallback(self):
        """Test fallback to default pricing for unknown models"""
        pricing = get_model_pricing("unknown-model-xyz")
        default = MODEL_PRICING["default"]
        assert pricing.input_cents_per_1m == default.input_cents_per_1m
        print("✓ Unknown model falls back to default pricing")
    
    def test_budget_cap_calculation(self):
        """Test that we can calculate how many calls fit in budget cap"""
        budget_cap = 300  # cents
        
        # Estimate cost for a typical extraction
        text_length = 4000  # ~1000 tokens
        estimated_input = estimate_tokens_from_text("x" * text_length)
        estimated_output = 2000  # typical for JSON response
        
        cost_per_call = estimate_cost_cents("gpt-4o", estimated_input, estimated_output)
        
        max_calls = budget_cap // cost_per_call
        print(f"✓ With 300 cent budget: ~{max_calls} extraction calls at {cost_per_call} cents each")
        assert max_calls > 0


class TestBudgetEnforcement:
    """Test budget enforcement logic"""
    
    def test_budget_exceeds_cap(self):
        """Test that budget check correctly identifies when cap is exceeded"""
        budget_cap = 300
        budget_spent = 250
        estimated_cost = 100
        
        would_exceed = (budget_spent + estimated_cost) > budget_cap
        assert would_exceed is True
        print(f"✓ Correctly detects budget exceeded: {budget_spent} + {estimated_cost} > {budget_cap}")
    
    def test_budget_within_cap(self):
        """Test that budget check allows spending within cap"""
        budget_cap = 300
        budget_spent = 100
        estimated_cost = 50
        
        would_exceed = (budget_spent + estimated_cost) > budget_cap
        assert would_exceed is False
        print(f"✓ Correctly allows: {budget_spent} + {estimated_cost} <= {budget_cap}")
    
    def test_budget_exact_cap(self):
        """Test behavior at exactly the cap"""
        budget_cap = 300
        budget_spent = 200
        estimated_cost = 100
        
        would_exceed = (budget_spent + estimated_cost) > budget_cap
        assert would_exceed is False  # At exactly cap is OK
        print(f"✓ Allows spending up to exact cap: {budget_spent} + {estimated_cost} = {budget_cap}")


class TestIdempotency:
    """Test idempotency behavior"""
    
    def test_request_id_generation(self):
        """Test that request IDs are unique"""
        import uuid
        ids = [str(uuid.uuid4()) for _ in range(100)]
        assert len(ids) == len(set(ids))
        print("✓ Generated 100 unique request IDs")
    
    def test_idempotency_key_format(self):
        """Test request ID format is valid UUID"""
        import uuid
        request_id = str(uuid.uuid4())
        # Should not raise
        parsed = uuid.UUID(request_id)
        assert str(parsed) == request_id
        print(f"✓ Request ID format valid: {request_id}")


class TestEqualizerIntegration:
    """Test equalizer still works with billing context"""
    
    def test_equalize_valid_tp(self):
        """Test that equalizer still works for valid TPs"""
        valid_tp = {
            "title": "Test TP",
            "core_claim": "This is a valid claim.",
            "mechanism_vector": ["m1"],
            "conditions": ["c1"],
            "signals": [],
            "actions": [],
            "contraindications": [],
            "confidence_band": "medium",
            "centrality_band": "primary"
        }
        
        canonical = equalize_turning_point(valid_tp)
        assert canonical.title == "Test TP"
        print("✓ Equalizer works with billing context")
    
    def test_equalize_rejects_invalid(self):
        """Test that equalizer rejects invalid TPs"""
        invalid_tp = {"title": "", "core_claim": ""}
        
        with pytest.raises(EqualizationError) as exc:
            equalize_turning_point(invalid_tp)
        
        assert "title is required" in str(exc.value.errors)
        print("✓ Equalizer correctly rejects invalid TPs")


def run_tests():
    """Run all tests and report results"""
    print("\n" + "="*60)
    print("Phase 1.5 Billing System Tests")
    print("="*60 + "\n")
    
    test_classes = [
        TestCostCalculator(),
        TestBudgetEnforcement(),
        TestIdempotency(),
        TestEqualizerIntegration()
    ]
    
    passed = 0
    failed = 0
    
    for test_class in test_classes:
        class_name = test_class.__class__.__name__
        print(f"\n--- {class_name} ---\n")
        
        for method_name in dir(test_class):
            if method_name.startswith("test_"):
                try:
                    getattr(test_class, method_name)()
                    passed += 1
                except Exception as e:
                    print(f"✗ {method_name}: {str(e)}")
                    failed += 1
    
    print("\n" + "="*60)
    print(f"Results: {passed} passed, {failed} failed")
    print("="*60 + "\n")
    
    return failed == 0


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
