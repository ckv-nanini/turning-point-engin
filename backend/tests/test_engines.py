"""
Tests for Phase 2 Reasoning Engines
Tests deterministic scoring, artifact filtering, and audit trail
"""
import pytest
import sys
sys.path.insert(0, '/app/backend')

from services.scoring import (
    normalize_text,
    extract_keywords,
    calculate_overlap,
    score_signal_overlap,
    score_condition_overlap,
    score_mechanism_overlap,
    get_centrality_bias,
    score_turning_point,
    rank_turning_points,
    get_recent_tp_ids_from_events,
    CENTRALITY_WEIGHTS
)


class TestNormalization:
    """Test text normalization functions"""
    
    def test_normalize_text(self):
        """Test basic text normalization"""
        result = normalize_text("  Hello   WORLD  ")
        assert result == "hello world"
        print("✓ Text normalized correctly")
    
    def test_normalize_empty(self):
        """Test empty text handling"""
        result = normalize_text("")
        assert result == ""
        result = normalize_text(None)
        assert result == ""
        print("✓ Empty text handled correctly")
    
    def test_extract_keywords(self):
        """Test keyword extraction"""
        text = "The quick brown fox jumps over the lazy dog"
        keywords = extract_keywords(text)
        # Stop words should be removed
        assert "the" not in keywords
        # Content words should be present
        assert "quick" in keywords
        assert "brown" in keywords
        assert "fox" in keywords
        assert "jumps" in keywords
        assert "lazy" in keywords
        assert "dog" in keywords
        print(f"✓ Extracted keywords: {keywords}")
    
    def test_extract_keywords_empty(self):
        """Test empty input"""
        assert extract_keywords("") == set()
        assert extract_keywords(None) == set()
        print("✓ Empty keyword extraction handled")


class TestOverlapCalculation:
    """Test overlap calculations"""
    
    def test_calculate_overlap_full(self):
        """Test full overlap"""
        set1 = {"a", "b", "c"}
        set2 = {"a", "b", "c"}
        result = calculate_overlap(set1, set2)
        assert result == 1.0
        print("✓ Full overlap = 1.0")
    
    def test_calculate_overlap_partial(self):
        """Test partial overlap"""
        set1 = {"a", "b", "c"}
        set2 = {"b", "c", "d"}
        result = calculate_overlap(set1, set2)
        # Intersection: {b, c} = 2, Union: {a, b, c, d} = 4
        assert result == 0.5
        print("✓ Partial overlap calculated correctly")
    
    def test_calculate_overlap_none(self):
        """Test no overlap"""
        set1 = {"a", "b"}
        set2 = {"c", "d"}
        result = calculate_overlap(set1, set2)
        assert result == 0.0
        print("✓ No overlap = 0.0")
    
    def test_calculate_overlap_empty(self):
        """Test empty sets"""
        assert calculate_overlap(set(), {"a"}) == 0.0
        assert calculate_overlap({"a"}, set()) == 0.0
        assert calculate_overlap(set(), set()) == 0.0
        print("✓ Empty sets handled correctly")


class TestCentralityBias:
    """Test centrality bias calculation"""
    
    def test_core_has_highest_bias(self):
        """Test core has highest weight"""
        core = get_centrality_bias("core", prefer_core=True)
        primary = get_centrality_bias("primary", prefer_core=True)
        secondary = get_centrality_bias("secondary", prefer_core=True)
        edge = get_centrality_bias("edge", prefer_core=True)
        
        assert core > primary > secondary > edge
        print(f"✓ Centrality order correct: core({core}) > primary({primary}) > secondary({secondary}) > edge({edge})")
    
    def test_unknown_centrality(self):
        """Test unknown centrality defaults to edge"""
        unknown = get_centrality_bias("unknown", prefer_core=True)
        edge = get_centrality_bias("edge", prefer_core=True)
        assert unknown == edge
        print("✓ Unknown centrality defaults to edge")


class TestTurningPointScoring:
    """Test individual TP scoring"""
    
    def test_score_tp_basic(self):
        """Test basic TP scoring"""
        tp = {
            "id": "tp-1",
            "signals": ["market growth", "consumer demand"],
            "conditions": ["stable economy"],
            "mechanism_vector": ["supply chain"],
            "centrality_band": "primary"
        }
        case_signals = {"market", "growth", "economy", "demand"}
        
        breakdown = score_turning_point(tp, case_signals)
        
        assert not breakdown.excluded
        assert breakdown.total_score > 0
        assert breakdown.signal_overlap_score > 0
        print(f"✓ Basic scoring: total={breakdown.total_score:.3f}")
    
    def test_score_tp_excluded_recent(self):
        """Test TP excluded when in recent path"""
        tp = {"id": "tp-1", "signals": [], "conditions": [], "mechanism_vector": [], "centrality_band": "core"}
        
        breakdown = score_turning_point(
            tp, 
            set(), 
            recent_tp_ids={"tp-1"}
        )
        
        assert breakdown.excluded is True
        assert breakdown.exclusion_reason == "already in recent path"
        print("✓ Recent TP correctly excluded")
    
    def test_score_tp_excluded_loop(self):
        """Test TP excluded when would create loop"""
        tp = {"id": "tp-2", "signals": [], "conditions": [], "mechanism_vector": [], "centrality_band": "core"}
        
        breakdown = score_turning_point(
            tp,
            set(),
            linked_tp_ids={"tp-2"}
        )
        
        assert breakdown.excluded is True
        assert breakdown.exclusion_reason == "would create loop"
        print("✓ Loop-creating TP correctly excluded")


class TestDeterministicRanking:
    """Test deterministic ranking behavior"""
    
    def test_ranking_is_deterministic(self):
        """Test same inputs produce same output"""
        tps = [
            {"id": "tp-1", "signals": ["signal1"], "conditions": [], "mechanism_vector": [], "centrality_band": "primary"},
            {"id": "tp-2", "signals": ["signal2"], "conditions": [], "mechanism_vector": [], "centrality_band": "core"},
            {"id": "tp-3", "signals": ["signal1"], "conditions": [], "mechanism_vector": [], "centrality_band": "primary"},
        ]
        case_state = "signal1 is important"
        
        # Run multiple times
        results = []
        for _ in range(5):
            ranked, trace = rank_turning_points(tps, case_state)
            results.append([tp["id"] for tp in ranked])
        
        # All results should be identical
        for i in range(1, len(results)):
            assert results[i] == results[0], f"Run {i} differs from run 0"
        
        print(f"✓ Deterministic ranking verified: {results[0]}")
    
    def test_ranking_tiebreaker_by_id(self):
        """Test tie-breaking uses ID for stability"""
        tps = [
            {"id": "zzz-tp", "signals": [], "conditions": [], "mechanism_vector": [], "centrality_band": "core"},
            {"id": "aaa-tp", "signals": [], "conditions": [], "mechanism_vector": [], "centrality_band": "core"},
        ]
        
        ranked, trace = rank_turning_points(tps, "")
        
        # With same scores, aaa should come first (ascending ID)
        assert ranked[0]["id"] == "aaa-tp"
        assert ranked[1]["id"] == "zzz-tp"
        print("✓ ID-based tie-breaking works correctly")
    
    def test_ranking_trace_completeness(self):
        """Test ranking trace contains all required fields"""
        tps = [
            {"id": "tp-1", "signals": ["signal"], "conditions": [], "mechanism_vector": [], "centrality_band": "core"}
        ]
        
        ranked, trace = rank_turning_points(tps, "signal context")
        
        # Check trace structure
        assert "engine" in trace.to_dict()
        assert "timestamp" in trace.to_dict()
        assert "candidate_pool_size" in trace.to_dict()
        assert "candidate_ids" in trace.to_dict()
        assert "scoring_breakdowns" in trace.to_dict()
        assert "exclusions" in trace.to_dict()
        assert "final_sort_keys" in trace.to_dict()
        assert "parameters" in trace.to_dict()
        
        assert trace.candidate_pool_size == 1
        assert "tp-1" in trace.candidate_ids
        print("✓ Ranking trace is complete")


class TestArtifactFiltering:
    """Test artifact-scoped filtering"""
    
    def test_filter_by_artifact(self):
        """Test TPs filtered by artifact_id"""
        tps = [
            {"id": "tp-1", "artifact_id": "art-1", "signals": [], "conditions": [], "mechanism_vector": [], "centrality_band": "core"},
            {"id": "tp-2", "artifact_id": "art-2", "signals": [], "conditions": [], "mechanism_vector": [], "centrality_band": "core"},
            {"id": "tp-3", "artifact_id": "art-1", "signals": [], "conditions": [], "mechanism_vector": [], "centrality_band": "core"},
        ]
        
        ranked, trace = rank_turning_points(tps, "", artifact_id="art-1")
        
        assert len(ranked) == 2
        assert all(tp["artifact_id"] == "art-1" for tp in ranked)
        print("✓ Artifact filtering works correctly")
    
    def test_no_filter_returns_all(self):
        """Test no artifact filter returns all TPs"""
        tps = [
            {"id": "tp-1", "artifact_id": "art-1", "signals": [], "conditions": [], "mechanism_vector": [], "centrality_band": "core"},
            {"id": "tp-2", "artifact_id": "art-2", "signals": [], "conditions": [], "mechanism_vector": [], "centrality_band": "core"},
        ]
        
        ranked, trace = rank_turning_points(tps, "")
        
        assert len(ranked) == 2
        print("✓ No filter returns all TPs")


class TestRecentPathExtraction:
    """Test extracting recent TPs from events"""
    
    def test_extract_from_tp_opened(self):
        """Test extracting TP IDs from tp_opened events"""
        events = [
            {"event_type": "tp_opened", "event_data": {"turning_point_id": "tp-1"}, "created_at": "2025-01-01T00:00:00Z"},
            {"event_type": "tp_opened", "event_data": {"turning_point_id": "tp-2"}, "created_at": "2025-01-01T00:01:00Z"},
        ]
        
        recent = get_recent_tp_ids_from_events(events)
        
        assert "tp-1" in recent
        assert "tp-2" in recent
        print(f"✓ Extracted recent TPs: {recent}")
    
    def test_extract_from_suggest_next(self):
        """Test extracting TP IDs from suggest_next_generated events"""
        events = [
            {"event_type": "suggest_next_generated", "event_data": {"recommended_tp_ids": ["tp-3", "tp-4"]}, "created_at": "2025-01-01T00:00:00Z"},
        ]
        
        recent = get_recent_tp_ids_from_events(events)
        
        assert "tp-3" in recent
        assert "tp-4" in recent
        print(f"✓ Extracted from suggest_next: {recent}")


class TestNoTPCandidatesUsage:
    """Verify tp_candidates are never used for ranking"""
    
    def test_scoring_only_uses_equalized_fields(self):
        """Test that scoring only uses fields from equalized TPs"""
        # A TP candidate would have is_trusted=False and validation_errors
        # Scoring should NOT check these fields
        tp = {
            "id": "tp-1",
            "signals": ["signal1"],
            "conditions": ["condition1"],
            "mechanism_vector": ["mechanism1"],
            "centrality_band": "core",
            # These fields exist on candidates but should be ignored
            "is_trusted": False,
            "validation_errors": ["some error"]
        }
        
        breakdown = score_turning_point(tp, {"signal1"})
        
        # Should score normally - is_trusted and validation_errors are ignored
        assert not breakdown.excluded
        assert breakdown.total_score > 0
        print("✓ Scoring ignores candidate-specific fields")


def run_tests():
    """Run all tests and report results"""
    print("\n" + "="*60)
    print("Phase 2 Reasoning Engines Tests")
    print("="*60 + "\n")
    
    test_classes = [
        TestNormalization(),
        TestOverlapCalculation(),
        TestCentralityBias(),
        TestTurningPointScoring(),
        TestDeterministicRanking(),
        TestArtifactFiltering(),
        TestRecentPathExtraction(),
        TestNoTPCandidatesUsage()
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
