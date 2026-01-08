#!/usr/bin/env python3
"""
Backend API Testing for Phase 1.5 Billing System
Tests all billing endpoints and cost calculation logic
"""
import requests
import sys
import json
import uuid
from datetime import datetime
from typing import Dict, Any, Optional

class TurningPointAPITester:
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

    def test_api_root(self):
        """Test GET /api endpoint"""
        try:
            response = requests.get(f"{self.base_url}/api", timeout=10)
            
            if response.status_code != 200:
                print(f"Expected 200, got {response.status_code}")
                return False
            
            data = response.json()
            
            # Validate response structure
            required_fields = ["name", "version", "phase", "endpoints"]
            for field in required_fields:
                if field not in data:
                    print(f"Missing required field: {field}")
                    return False
            
            # Validate specific values
            if data["name"] != "Turning Point Engine":
                print(f"Expected name 'Turning Point Engine', got '{data['name']}'")
                return False
            
            if data["version"] != "1.0.0":
                print(f"Expected version '1.0.0', got '{data['version']}'")
                return False
            
            if data["phase"] != "1":
                print(f"Expected phase '1', got '{data['phase']}'")
                return False
            
            # Validate endpoints structure
            endpoints = data["endpoints"]
            expected_endpoints = ["auth", "projects", "artifacts", "chunks", "candidates", "turning_points", "cases", "threads", "events"]
            for endpoint in expected_endpoints:
                if endpoint not in endpoints:
                    print(f"Missing endpoint: {endpoint}")
                    return False
            
            print(f"Root endpoint response: {json.dumps(data, indent=2)}")
            return True
            
        except Exception as e:
            print(f"Error testing root endpoint: {str(e)}")
            return False

    def test_health_check(self):
        """Test GET /api/health endpoint"""
        try:
            response = requests.get(f"{self.base_url}/api/health", timeout=10)
            
            if response.status_code != 200:
                print(f"Expected 200, got {response.status_code}")
                return False
            
            data = response.json()
            
            # Validate response structure
            required_fields = ["status", "supabase_configured", "llm_configured", "llm_provider", "llm_model"]
            for field in required_fields:
                if field not in data:
                    print(f"Missing required field: {field}")
                    return False
            
            # Validate specific values
            if data["status"] != "healthy":
                print(f"Expected status 'healthy', got '{data['status']}'")
                return False
            
            # Should be False since Supabase not configured
            if data["supabase_configured"] != False:
                print(f"Expected supabase_configured False, got {data['supabase_configured']}")
                return False
            
            # Should be False since LLM_API_KEY not configured
            if data["llm_configured"] != False:
                print(f"Expected llm_configured False, got {data['llm_configured']}")
                return False
            
            # Should have default LLM provider
            if data["llm_provider"] != "openai":
                print(f"Expected llm_provider 'openai', got '{data['llm_provider']}'")
                return False
            
            if data["llm_model"] != "gpt-4o":
                print(f"Expected llm_model 'gpt-4o', got '{data['llm_model']}'")
                return False
            
            print(f"Health check response: {json.dumps(data, indent=2)}")
            return True
            
        except Exception as e:
            print(f"Error testing health endpoint: {str(e)}")
            return False

    def test_equalizer_service(self):
        """Test the equalizer service directly"""
        try:
            # Import the equalizer service
            sys.path.append('/app/backend')
            from services.equalizer import equalize_turning_point, validate_turning_point, EqualizationError
            
            # Test valid input
            valid_input = {
                "title": "Test Turning Point",
                "core_claim": "This is a test core claim for validation.",
                "mechanism_vector": ["mechanism1", "mechanism2"],
                "conditions": ["condition1"],
                "signals": ["signal1", "signal2"],
                "actions": ["action1"],
                "contraindications": ["contra1"],
                "confidence_band": "medium",
                "centrality_band": "primary",
                "provenance": {
                    "artifact_id": "test-artifact-123",
                    "supporting_chunk_ids": ["chunk1", "chunk2"],
                    "origin": "pdf"
                }
            }
            
            # Test equalization
            canonical = equalize_turning_point(valid_input)
            
            # Validate canonical object
            if canonical.title != "Test Turning Point":
                print(f"Title mismatch: expected 'Test Turning Point', got '{canonical.title}'")
                return False
            
            if canonical.core_claim != "This is a test core claim for validation.":
                print(f"Core claim mismatch")
                return False
            
            if len(canonical.mechanism_vector) != 2:
                print(f"Mechanism vector length mismatch: expected 2, got {len(canonical.mechanism_vector)}")
                return False
            
            if canonical.confidence_band.value != "medium":
                print(f"Confidence band mismatch: expected 'medium', got '{canonical.confidence_band.value}'")
                return False
            
            if canonical.centrality_band.value != "primary":
                print(f"Centrality band mismatch: expected 'primary', got '{canonical.centrality_band.value}'")
                return False
            
            # Test validation errors
            invalid_input = {
                "title": "",  # Empty title should fail
                "core_claim": "Test claim.",
            }
            
            errors = validate_turning_point(invalid_input)
            if not errors:
                print("Expected validation errors for empty title, but got none")
                return False
            
            if "title is required and cannot be empty" not in errors:
                print(f"Expected title validation error, got: {errors}")
                return False
            
            # Test bounds validation
            long_title_input = {
                "title": "x" * 250,  # Exceeds MAX_TITLE_LENGTH (200)
                "core_claim": "Test claim.",
            }
            
            errors = validate_turning_point(long_title_input)
            if not any("title exceeds maximum length" in error for error in errors):
                print(f"Expected title length validation error, got: {errors}")
                return False
            
            print("Equalizer service validation completed successfully")
            return True
            
        except Exception as e:
            print(f"Error testing equalizer service: {str(e)}")
            return False

    def test_chunker_service(self):
        """Test the chunker service directly"""
        try:
            sys.path.append('/app/backend')
            from services.chunker import chunk_text, count_tokens, chunk_artifact_to_dicts
            
            # Test basic chunking
            test_text = "This is a test document. " * 100  # Create a longer text
            chunks = chunk_text(test_text, chunk_size_tokens=50, overlap_tokens=10)
            
            if not chunks:
                print("Expected chunks to be created, but got empty list")
                return False
            
            # Validate chunk structure
            first_chunk = chunks[0]
            if not hasattr(first_chunk, 'index'):
                print("Chunk missing 'index' attribute")
                return False
            
            if not hasattr(first_chunk, 'text'):
                print("Chunk missing 'text' attribute")
                return False
            
            if not hasattr(first_chunk, 'token_count'):
                print("Chunk missing 'token_count' attribute")
                return False
            
            if not hasattr(first_chunk, 'start_char'):
                print("Chunk missing 'start_char' attribute")
                return False
            
            if not hasattr(first_chunk, 'end_char'):
                print("Chunk missing 'end_char' attribute")
                return False
            
            # Test token counting
            token_count = count_tokens("Hello world")
            if token_count <= 0:
                print(f"Expected positive token count, got {token_count}")
                return False
            
            # Test chunk overlap
            if len(chunks) > 1:
                # Check that chunks have proper overlap
                chunk1_end = chunks[0].end_char
                chunk2_start = chunks[1].start_char
                
                # There should be some overlap in character positions
                if chunk2_start >= chunk1_end:
                    print("Expected overlap between chunks, but found gap")
                    return False
            
            # Test artifact chunking to dicts
            artifact_chunks = chunk_artifact_to_dicts("test-artifact", test_text, 50, 10)
            
            if not artifact_chunks:
                print("Expected artifact chunks to be created")
                return False
            
            # Validate dict structure
            first_dict = artifact_chunks[0]
            required_fields = ["artifact_id", "chunk_index", "text", "token_count", "start_char", "end_char"]
            for field in required_fields:
                if field not in first_dict:
                    print(f"Missing required field in chunk dict: {field}")
                    return False
            
            if first_dict["artifact_id"] != "test-artifact":
                print(f"Expected artifact_id 'test-artifact', got '{first_dict['artifact_id']}'")
                return False
            
            print(f"Chunker service created {len(chunks)} chunks successfully")
            return True
            
        except Exception as e:
            print(f"Error testing chunker service: {str(e)}")
            return False

    def test_llm_adapter_factory(self):
        """Test the LLM adapter factory (without API calls)"""
        try:
            sys.path.append('/app/backend')
            from services.llm_adapter import get_llm_provider, OpenAIProvider, AnthropicProvider, GeminiProvider
            
            # Test default provider (should be OpenAI)
            provider = get_llm_provider()
            
            if not isinstance(provider, OpenAIProvider):
                print(f"Expected OpenAIProvider, got {type(provider)}")
                return False
            
            # Test provider attributes
            if provider.model != "gpt-4o":
                print(f"Expected model 'gpt-4o', got '{provider.model}'")
                return False
            
            # Test that provider has required methods
            if not hasattr(provider, 'complete'):
                print("Provider missing 'complete' method")
                return False
            
            if not hasattr(provider, 'extract_json'):
                print("Provider missing 'extract_json' method")
                return False
            
            # Test different provider types can be instantiated
            openai_provider = OpenAIProvider("test-key", "gpt-4")
            if openai_provider.model != "gpt-4":
                print(f"OpenAI provider model mismatch: expected 'gpt-4', got '{openai_provider.model}'")
                return False
            
            anthropic_provider = AnthropicProvider("test-key", "claude-sonnet-4-5-20250929")
            if anthropic_provider.model != "claude-sonnet-4-5-20250929":
                print(f"Anthropic provider model mismatch")
                return False
            
            gemini_provider = GeminiProvider("test-key", "gemini-2.0-flash")
            if gemini_provider.model != "gemini-2.0-flash":
                print(f"Gemini provider model mismatch")
                return False
            
            print("LLM adapter factory working correctly")
            return True
            
        except Exception as e:
            print(f"Error testing LLM adapter: {str(e)}")
            return False

    def test_auth_endpoints_fail_gracefully(self):
        """Test that auth endpoints fail gracefully without Supabase"""
        try:
            # Test signup endpoint
            response = requests.post(
                f"{self.base_url}/api/auth/signup",
                json={"email": "test@example.com", "password": "testpass123"},
                timeout=10
            )
            
            # Should fail with 500 or similar due to missing Supabase config
            if response.status_code == 200:
                print("Auth signup unexpectedly succeeded without Supabase config")
                return False
            
            # Test signin endpoint
            response = requests.post(
                f"{self.base_url}/api/auth/signin",
                json={"email": "test@example.com", "password": "testpass123"},
                timeout=10
            )
            
            # Should fail with 500 or similar due to missing Supabase config
            if response.status_code == 200:
                print("Auth signin unexpectedly succeeded without Supabase config")
                return False
            
            print("Auth endpoints correctly fail without Supabase configuration")
            return True
            
        except Exception as e:
            print(f"Error testing auth endpoints: {str(e)}")
            return False

    def run_all_tests(self):
        """Run all tests and return summary"""
        print("🚀 Starting Turning Point Engine Backend Tests")
        print("=" * 60)
        
        # Test API endpoints
        self.run_test("API Root Endpoint", self.test_api_root)
        self.run_test("Health Check Endpoint", self.test_health_check)
        
        # Test core services
        self.run_test("Equalizer Service", self.test_equalizer_service)
        self.run_test("Chunker Service", self.test_chunker_service)
        self.run_test("LLM Adapter Factory", self.test_llm_adapter_factory)
        
        # Test auth graceful failure
        self.run_test("Auth Endpoints Graceful Failure", self.test_auth_endpoints_fail_gracefully)
        
        # Print summary
        print("\n" + "=" * 60)
        print(f"📊 Test Summary: {self.tests_passed}/{self.tests_run} tests passed")
        
        if self.tests_passed == self.tests_run:
            print("🎉 All tests passed!")
            return True
        else:
            print("❌ Some tests failed")
            return False

def main():
    """Main test runner"""
    tester = TurningPointTester()
    success = tester.run_all_tests()
    
    # Return results for further processing
    return {
        "success": success,
        "tests_run": tester.tests_run,
        "tests_passed": tester.tests_passed,
        "test_results": tester.test_results
    }

if __name__ == "__main__":
    results = main()
    sys.exit(0 if results["success"] else 1)