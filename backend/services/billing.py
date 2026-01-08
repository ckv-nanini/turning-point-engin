"""
Billing service for LLM usage enforcement
Non-bypassable cost guard via database RPCs
"""
import uuid
import logging
from typing import Optional, Dict, Any, Tuple
from dataclasses import dataclass
from enum import Enum

from services.supabase_client import get_admin_client
from services.cost_calculator import (
    calculate_cost_cents, 
    estimate_cost_cents, 
    estimate_tokens_from_text
)
from config import settings

logger = logging.getLogger(__name__)


class BillingStatus(str, Enum):
    RESERVED = "reserved"
    FINALIZED = "finalized"
    VOID = "void"


@dataclass
class AuthorizationResult:
    """Result of budget authorization"""
    ok: bool
    ledger_id: Optional[str] = None
    remaining_case_cents: Optional[int] = None
    error: Optional[str] = None
    idempotent: bool = False


@dataclass
class FinalizationResult:
    """Result of usage finalization"""
    ok: bool
    spent: int = 0
    remaining: int = 0
    final_cost: int = 0
    error: Optional[str] = None
    idempotent: bool = False


class BudgetExhaustedError(Exception):
    """Raised when case budget is exhausted"""
    def __init__(self, message: str, spent: int = 0, cap: int = 300):
        self.message = message
        self.spent = spent
        self.cap = cap
        super().__init__(self.message)


class BillingService:
    """
    Billing service that enforces authorize→finalize pattern.
    All LLM calls must go through this service.
    """
    
    def __init__(self, access_token: str):
        """Initialize with user's access token for RLS-respecting calls"""
        self.access_token = access_token
        self._client = None
    
    @property
    def client(self):
        """Get authenticated Supabase client"""
        if self._client is None:
            from supabase import create_client
            self._client = create_client(
                settings.SUPABASE_URL,
                settings.SUPABASE_ANON_KEY
            )
            # Set the user's session for RLS
            self._client.auth.set_session(self.access_token, "")
        return self._client
    
    def generate_request_id(self) -> str:
        """Generate unique request ID for idempotency"""
        return str(uuid.uuid4())
    
    def authorize_usage(
        self,
        case_id: str,
        request_id: str,
        action: str,
        estimated_cost_cents: int,
        model: Optional[str] = None,
        meta: Optional[Dict[str, Any]] = None
    ) -> AuthorizationResult:
        """
        Authorize budget usage before LLM call.
        Must be called before any LLM operation.
        
        Args:
            case_id: The case to charge
            request_id: Unique idempotency key
            action: Action type (e.g., 'candidates_extract')
            estimated_cost_cents: Estimated cost for reservation
            model: LLM model being used
            meta: Additional metadata
        
        Returns:
            AuthorizationResult with ok status and ledger_id
        """
        try:
            result = self.client.rpc(
                'authorize_usage',
                {
                    'p_case_id': case_id,
                    'p_request_id': request_id,
                    'p_action': action,
                    'p_estimated_cost_cents': estimated_cost_cents,
                    'p_model': model,
                    'p_meta': meta or {}
                }
            ).execute()
            
            if result.data:
                data = result.data
                if data.get('ok'):
                    return AuthorizationResult(
                        ok=True,
                        ledger_id=data.get('ledger_id'),
                        remaining_case_cents=data.get('remaining_case_cents'),
                        idempotent=data.get('idempotent', False)
                    )
                else:
                    error = data.get('error', 'Authorization failed')
                    logger.warning(f"Authorization denied: {error}")
                    return AuthorizationResult(ok=False, error=error)
            
            return AuthorizationResult(ok=False, error="No response from authorize_usage")
            
        except Exception as e:
            logger.error(f"Authorization error: {str(e)}")
            return AuthorizationResult(ok=False, error=str(e))
    
    def finalize_usage(
        self,
        request_id: str,
        input_tokens: int,
        output_tokens: int,
        final_cost_cents: int,
        status: str = "finalized"
    ) -> FinalizationResult:
        """
        Finalize usage after LLM call completes.
        
        Args:
            request_id: The idempotency key from authorization
            input_tokens: Actual input tokens used
            output_tokens: Actual output tokens used
            final_cost_cents: Actual cost in cents
            status: 'finalized' or 'void'
        
        Returns:
            FinalizationResult with updated budget info
        """
        try:
            result = self.client.rpc(
                'finalize_usage',
                {
                    'p_request_id': request_id,
                    'p_input_tokens': input_tokens,
                    'p_output_tokens': output_tokens,
                    'p_final_cost_cents': final_cost_cents,
                    'p_status': status
                }
            ).execute()
            
            if result.data:
                data = result.data
                if data.get('ok'):
                    return FinalizationResult(
                        ok=True,
                        spent=data.get('spent', 0),
                        remaining=data.get('remaining', 0),
                        final_cost=data.get('final_cost', final_cost_cents),
                        idempotent=data.get('idempotent', False)
                    )
                else:
                    return FinalizationResult(
                        ok=False,
                        error=data.get('error', 'Finalization failed')
                    )
            
            return FinalizationResult(ok=False, error="No response from finalize_usage")
            
        except Exception as e:
            logger.error(f"Finalization error: {str(e)}")
            return FinalizationResult(ok=False, error=str(e))
    
    def void_usage(self, request_id: str) -> FinalizationResult:
        """
        Void a reserved usage (e.g., if LLM call fails).
        """
        return self.finalize_usage(
            request_id=request_id,
            input_tokens=0,
            output_tokens=0,
            final_cost_cents=0,
            status="void"
        )
    
    def get_case_budget(self, case_id: str) -> Dict[str, Any]:
        """
        Get current budget status for a case.
        """
        try:
            result = self.client.rpc(
                'get_case_budget',
                {'p_case_id': case_id}
            ).execute()
            
            if result.data and result.data.get('ok'):
                return result.data
            
            return {'ok': False, 'error': result.data.get('error') if result.data else 'Unknown error'}
            
        except Exception as e:
            logger.error(f"Get budget error: {str(e)}")
            return {'ok': False, 'error': str(e)}


class BilledLLMWrapper:
    """
    Wrapper that enforces billing around LLM calls.
    Use this instead of calling LLM adapter directly.
    """
    
    def __init__(self, billing_service: BillingService, case_id: str):
        self.billing = billing_service
        self.case_id = case_id
        self.model = settings.LLM_MODEL
    
    async def complete_with_billing(
        self,
        messages: list,
        action: str,
        **kwargs
    ) -> Tuple[str, Dict[str, Any]]:
        """
        Execute LLM completion with billing enforcement.
        
        Returns:
            Tuple of (response_text, usage_info)
        """
        from services.llm_adapter import get_llm
        
        # Generate request ID for idempotency
        request_id = self.billing.generate_request_id()
        
        # Estimate cost
        input_text = " ".join([m.get("content", "") for m in messages])
        estimated_input_tokens = estimate_tokens_from_text(input_text)
        estimated_cost = estimate_cost_cents(
            self.model,
            estimated_input_tokens,
            estimated_output_tokens=1000
        )
        
        # Authorize
        auth_result = self.billing.authorize_usage(
            case_id=self.case_id,
            request_id=request_id,
            action=action,
            estimated_cost_cents=estimated_cost,
            model=self.model,
            meta={"message_count": len(messages)}
        )
        
        if not auth_result.ok:
            raise BudgetExhaustedError(
                auth_result.error or "Budget authorization failed"
            )
        
        try:
            # Execute LLM call
            llm = get_llm()
            response = await llm.complete(messages, **kwargs)
            
            # Calculate actual cost (simplified - would need token counts from API)
            output_tokens = estimate_tokens_from_text(response)
            actual_cost = calculate_cost_cents(
                self.model,
                estimated_input_tokens,
                output_tokens
            )
            
            # Finalize
            final_result = self.billing.finalize_usage(
                request_id=request_id,
                input_tokens=estimated_input_tokens,
                output_tokens=output_tokens,
                final_cost_cents=actual_cost
            )
            
            usage_info = {
                "request_id": request_id,
                "input_tokens": estimated_input_tokens,
                "output_tokens": output_tokens,
                "cost_cents": actual_cost,
                "remaining_cents": final_result.remaining,
                "spent_cents": final_result.spent
            }
            
            return response, usage_info
            
        except Exception as e:
            # Void the reservation on failure
            self.billing.void_usage(request_id)
            raise
    
    async def extract_json_with_billing(
        self,
        prompt: str,
        system_prompt: str,
        action: str
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """
        Execute JSON extraction with billing enforcement.
        """
        from services.llm_adapter import get_llm
        
        request_id = self.billing.generate_request_id()
        
        # Estimate cost
        estimated_input_tokens = estimate_tokens_from_text(prompt + (system_prompt or ""))
        estimated_cost = estimate_cost_cents(
            self.model,
            estimated_input_tokens,
            estimated_output_tokens=2000  # JSON responses tend to be larger
        )
        
        # Authorize
        auth_result = self.billing.authorize_usage(
            case_id=self.case_id,
            request_id=request_id,
            action=action,
            estimated_cost_cents=estimated_cost,
            model=self.model
        )
        
        if not auth_result.ok:
            raise BudgetExhaustedError(
                auth_result.error or "Budget authorization failed"
            )
        
        try:
            llm = get_llm()
            result = await llm.extract_json(prompt, system_prompt)
            
            # Estimate output tokens from result
            import json
            output_text = json.dumps(result)
            output_tokens = estimate_tokens_from_text(output_text)
            actual_cost = calculate_cost_cents(
                self.model,
                estimated_input_tokens,
                output_tokens
            )
            
            final_result = self.billing.finalize_usage(
                request_id=request_id,
                input_tokens=estimated_input_tokens,
                output_tokens=output_tokens,
                final_cost_cents=actual_cost
            )
            
            usage_info = {
                "request_id": request_id,
                "input_tokens": estimated_input_tokens,
                "output_tokens": output_tokens,
                "cost_cents": actual_cost,
                "remaining_cents": final_result.remaining,
                "spent_cents": final_result.spent
            }
            
            return result, usage_info
            
        except Exception as e:
            self.billing.void_usage(request_id)
            raise


def get_billing_service(access_token: str) -> BillingService:
    """Factory function to create billing service"""
    return BillingService(access_token)


def get_billed_llm(access_token: str, case_id: str) -> BilledLLMWrapper:
    """Factory function to create billed LLM wrapper"""
    billing = BillingService(access_token)
    return BilledLLMWrapper(billing, case_id)
