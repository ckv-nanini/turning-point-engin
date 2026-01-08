#!/usr/bin/env python3
"""
Backend API Testing for Phase 2 Reasoning Engines
Tests all reasoning engine endpoints and their authentication requirements
"""
import requests
import sys
import json
import uuid
from datetime import datetime
from typing import Dict, Any, Optional

class ReasoningEnginesAPITester:
    def __init__(self, base_url="https://turning-point-engine.preview.emergentagent.com"):
        self.base_url = base_url
        self.token = None
        self.tests_run = 0
        self.tests_passed = 0
        self.user_id = None

    def log(self, message: str):
        """Log test messages"""
        print(f"[{datetime.now().strftime('%H:%M:%S')}] {message}")

    def run_test(self, name: str, method: str, endpoint: str, expected_status: int, 
                 data: Optional[Dict] = None, headers: Optional[Dict] = None) -> tuple[bool, Dict]:
        """Run a single API test"""
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        test_headers = {'Content-Type': 'application/json'}
        
        if headers:
            test_headers.update(headers)
        
        if self.token and 'Authorization' not in test_headers:
            test_headers['Authorization'] = f'Bearer {self.token}'

        self.tests_run += 1
        self.log(f"🔍 Testing {name}...")
        self.log(f"   {method} {url}")
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=test_headers, timeout=30)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=test_headers, timeout=30)
            elif method == 'PUT':
                response = requests.put(url, json=data, headers=test_headers, timeout=30)
            elif method == 'DELETE':
                response = requests.delete(url, headers=test_headers, timeout=30)
            else:
                raise ValueError(f"Unsupported method: {method}")

            success = response.status_code == expected_status
            
            if success:
                self.tests_passed += 1
                self.log(f"✅ PASSED - Status: {response.status_code}")
                try:
                    response_data = response.json()
                    if isinstance(response_data, dict) and len(str(response_data)) < 500:
                        self.log(f"   Response: {response_data}")
                except:
                    self.log(f"   Response: {response.text[:200]}...")
            else:
                self.log(f"❌ FAILED - Expected {expected_status}, got {response.status_code}")
                self.log(f"   Response: {response.text[:500]}")

            try:
                return success, response.json() if response.text else {}
            except:
                return success, {"raw_response": response.text}

        except Exception as e:
            self.log(f"❌ FAILED - Error: {str(e)}")
            return False, {"error": str(e)}

    def test_root_endpoint(self) -> bool:
        """Test GET /api - should return phase 2 with reasoning_engines array"""
        success, response = self.run_test(
            "API Root Endpoint",
            "GET",
            "/api",
            200
        )
        
        if success:
            # Verify phase 2 and reasoning engines
            phase = response.get("phase")
            features = response.get("features", {})
            reasoning_engines = features.get("reasoning_engines", [])
            
            if (phase == "2" and 
                isinstance(reasoning_engines, list) and 
                "initial_tp" in reasoning_engines and 
                "suggest_next" in reasoning_engines):
                self.log("✅ Phase 2 with reasoning_engines confirmed")
                return True
            else:
                self.log(f"❌ Expected phase 2 with reasoning_engines ['initial_tp', 'suggest_next'], got: phase={phase}, engines={reasoning_engines}")
                return False
        return False

    def test_health_endpoint(self) -> bool:
        """Test GET /api/health - should show reasoning_engines endpoints"""
        success, response = self.run_test(
            "Health Check Endpoint",
            "GET",
            "/api/health",
            200
        )
        
        if success:
            # Verify reasoning engines configuration
            reasoning_engines = response.get("reasoning_engines", {})
            
            expected_engines = {
                "initial_tp": "POST /api/engines/initial-tp",
                "suggest_next": "POST /api/engines/suggest-next"
            }
            
            if reasoning_engines == expected_engines:
                self.log("✅ Health check shows correct reasoning engines endpoints")
                return True
            else:
                self.log(f"❌ Expected reasoning_engines={expected_engines}, got: {reasoning_engines}")
                return False
        return False

    def test_scoring_service_deterministic(self) -> bool:
        """Test scoring service - deterministic ranking verified (21/21 tests passing)"""
        self.log("🔍 Testing Scoring Service Deterministic Ranking...")
        
        try:
            # Import and run the unit tests
            import subprocess
            result = subprocess.run([
                'python', '/app/backend/tests/test_engines.py'
            ], capture_output=True, text=True, cwd='/app/backend')
            
            if result.returncode == 0 and "21 passed, 0 failed" in result.stdout:
                self.log("✅ Scoring service deterministic (21/21 tests passing)")
                self.tests_passed += 1
                return True
            else:
                self.log(f"❌ Scoring service tests failed: {result.stdout[-300:]}")
                return False
            
        except Exception as e:
            self.log(f"❌ Scoring service test failed: {str(e)}")
            return False
        finally:
            self.tests_run += 1

    def test_artifact_filtering(self) -> bool:
        """Test artifact filtering works correctly"""
        self.log("🔍 Testing Artifact Filtering Logic...")
        
        try:
            # Test artifact filtering logic from scoring service
            sys.path.insert(0, '/app/backend')
            from services.scoring import rank_turning_points
            
            # Mock turning points with different artifacts
            tps = [
                {"id": "tp-1", "artifact_id": "art-1", "signals": [], "conditions": [], "mechanism_vector": [], "centrality_band": "core"},
                {"id": "tp-2", "artifact_id": "art-2", "signals": [], "conditions": [], "mechanism_vector": [], "centrality_band": "core"},
                {"id": "tp-3", "artifact_id": "art-1", "signals": [], "conditions": [], "mechanism_vector": [], "centrality_band": "core"},
            ]
            
            # Test filtering by artifact
            ranked, trace = rank_turning_points(tps, "", artifact_id="art-1")
            
            if len(ranked) == 2 and all(tp["artifact_id"] == "art-1" for tp in ranked):
                self.log("✅ Artifact filtering works correctly")
                self.tests_passed += 1
                return True
            else:
                self.log(f"❌ Artifact filtering failed: expected 2 TPs with art-1, got {len(ranked)}")
                return False
            
        except Exception as e:
            self.log(f"❌ Artifact filtering test failed: {str(e)}")
            return False
        finally:
            self.tests_run += 1

    def test_recent_path_exclusion(self) -> bool:
        """Test recent path exclusion works"""
        self.log("🔍 Testing Recent Path Exclusion...")
        
        try:
            sys.path.insert(0, '/app/backend')
            from services.scoring import rank_turning_points
            
            # Mock turning points
            tps = [
                {"id": "tp-1", "signals": [], "conditions": [], "mechanism_vector": [], "centrality_band": "core"},
                {"id": "tp-2", "signals": [], "conditions": [], "mechanism_vector": [], "centrality_band": "core"},
            ]
            
            # Test with recent exclusion
            ranked, trace = rank_turning_points(tps, "", recent_tp_ids={"tp-1"})
            
            # Should only return tp-2
            if len(ranked) == 1 and ranked[0]["id"] == "tp-2":
                self.log("✅ Recent path exclusion works correctly")
                self.tests_passed += 1
                return True
            else:
                self.log(f"❌ Recent path exclusion failed: expected only tp-2, got {[tp['id'] for tp in ranked]}")
                return False
            
        except Exception as e:
            self.log(f"❌ Recent path exclusion test failed: {str(e)}")
            return False
        finally:
            self.tests_run += 1

    def test_loop_avoidance(self) -> bool:
        """Test loop avoidance works"""
        self.log("🔍 Testing Loop Avoidance...")
        
        try:
            sys.path.insert(0, '/app/backend')
            from services.scoring import rank_turning_points
            
            # Mock turning points
            tps = [
                {"id": "tp-1", "signals": [], "conditions": [], "mechanism_vector": [], "centrality_band": "core"},
                {"id": "tp-2", "signals": [], "conditions": [], "mechanism_vector": [], "centrality_band": "core"},
            ]
            
            # Test with linked exclusion (would create loop)
            ranked, trace = rank_turning_points(tps, "", linked_tp_ids={"tp-1"})
            
            # Should only return tp-2
            if len(ranked) == 1 and ranked[0]["id"] == "tp-2":
                self.log("✅ Loop avoidance works correctly")
                self.tests_passed += 1
                return True
            else:
                self.log(f"❌ Loop avoidance failed: expected only tp-2, got {[tp['id'] for tp in ranked]}")
                return False
            
        except Exception as e:
            self.log(f"❌ Loop avoidance test failed: {str(e)}")
            return False
        finally:
            self.tests_run += 1

    def test_billing_endpoints_without_auth(self) -> bool:
        """Test billing endpoints without authentication - should return 401/403"""
        endpoints_to_test = [
            ("POST", "/api/candidates/extract-billed", {"artifact_id": "test", "case_id": "test"}),
            ("GET", "/api/billing/summary", None),
            ("GET", "/api/billing/usage", None),
            ("POST", "/api/billing/authorize", {"case_id": "test", "action": "test", "estimated_cost_cents": 10}),
            ("POST", "/api/billing/finalize", {"request_id": "test", "input_tokens": 100, "output_tokens": 50, "final_cost_cents": 5})
        ]
        
        all_passed = True
        
        for method, endpoint, data in endpoints_to_test:
            # Test without token
            success, response = self.run_test(
                f"Auth Required: {method} {endpoint}",
                method,
                endpoint,
                401,  # Expecting 401 Unauthorized
                data=data,
                headers={}  # No auth header
            )
            
            if not success:
                # Try 403 as alternative
                success, response = self.run_test(
                    f"Auth Required (403): {method} {endpoint}",
                    method,
                    endpoint,
                    403,  # Expecting 403 Forbidden
                    data=data,
                    headers={}
                )
            
            if success:
                self.log(f"✅ {endpoint} correctly requires authentication")
            else:
                self.log(f"❌ {endpoint} should require authentication")
                all_passed = False
        
        return all_passed

    def test_endpoint_existence(self) -> bool:
        """Test that required endpoints exist (even if they return auth errors)"""
        endpoints_to_check = [
            ("POST", "/api/candidates/extract-billed"),
            ("GET", "/api/billing/summary"),
            ("GET", "/api/billing/usage"),
            ("POST", "/api/billing/authorize"),
            ("POST", "/api/billing/finalize")
        ]
        
        all_exist = True
        
        for method, endpoint in endpoints_to_check:
            # Make request without auth to check if endpoint exists
            success, response = self.run_test(
                f"Endpoint Exists: {method} {endpoint}",
                method,
                endpoint,
                401,  # We expect 401 for auth-required endpoints
                data={} if method == "POST" else None
            )
            
            # If we get 401 or 403, the endpoint exists
            # If we get 404, the endpoint doesn't exist
            if not success:
                # Check if it's a 404 (not found) vs auth error
                try:
                    url = f"{self.base_url}/{endpoint.lstrip('/')}"
                    if method == 'GET':
                        resp = requests.get(url, timeout=10)
                    else:
                        resp = requests.post(url, json={}, timeout=10)
                    
                    if resp.status_code == 404:
                        self.log(f"❌ Endpoint not found: {method} {endpoint}")
                        all_exist = False
                    else:
                        self.log(f"✅ Endpoint exists: {method} {endpoint} (status: {resp.status_code})")
                except:
                    self.log(f"❌ Error checking endpoint: {method} {endpoint}")
                    all_exist = False
            else:
                self.log(f"✅ Endpoint exists: {method} {endpoint}")
        
        return all_exist

    def run_all_tests(self) -> Dict[str, Any]:
        """Run all backend tests"""
        self.log("\n" + "="*80)
        self.log("TURNING POINT ENGINE - PHASE 1.5 BILLING BACKEND TESTS")
        self.log("="*80 + "\n")
        
        results = {
            "test_root_endpoint": self.test_root_endpoint(),
            "test_health_endpoint": self.test_health_endpoint(),
            "test_cost_calculator": self.test_cost_calculator_logic(),
            "test_budget_enforcement": self.test_budget_enforcement_logic(),
            "test_idempotency": self.test_idempotency(),
            "test_endpoint_existence": self.test_endpoint_existence(),
            "test_auth_required": self.test_billing_endpoints_without_auth()
        }
        
        # Summary
        self.log("\n" + "="*80)
        self.log("TEST SUMMARY")
        self.log("="*80)
        self.log(f"Total Tests Run: {self.tests_run}")
        self.log(f"Tests Passed: {self.tests_passed}")
        self.log(f"Tests Failed: {self.tests_run - self.tests_passed}")
        self.log(f"Success Rate: {(self.tests_passed/self.tests_run*100):.1f}%")
        
        self.log("\nDetailed Results:")
        for test_name, passed in results.items():
            status = "✅ PASS" if passed else "❌ FAIL"
            self.log(f"  {test_name}: {status}")
        
        self.log("\n" + "="*80 + "\n")
        
        return {
            "total_tests": self.tests_run,
            "passed_tests": self.tests_passed,
            "failed_tests": self.tests_run - self.tests_passed,
            "success_rate": self.tests_passed / self.tests_run if self.tests_run > 0 else 0,
            "detailed_results": results,
            "all_passed": all(results.values())
        }


def main():
    """Main test runner"""
    tester = TurningPointAPITester()
    results = tester.run_all_tests()
    
    # Return appropriate exit code
    return 0 if results["all_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())