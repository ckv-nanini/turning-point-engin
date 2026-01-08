-- ============================================
-- Phase 1.5: Wallet + Per-Case Budget Cap
-- Non-bypassable cost guard: 300 cents ($3) per case
-- ============================================

-- ============================================
-- PROFILES TABLE
-- User wallet and metadata
-- ============================================
CREATE TABLE IF NOT EXISTS profiles (
    user_id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    wallet_balance_cents INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- RLS for profiles
ALTER TABLE profiles ENABLE ROW LEVEL SECURITY;

-- Users can only view their own profile
CREATE POLICY "Users can view own profile" ON profiles
    FOR SELECT USING (auth.uid() = user_id);

-- NO UPDATE POLICY - wallet fields can only be modified by server via RPC
-- NO INSERT POLICY for regular users - profiles created by RPC/trigger

-- ============================================
-- EXTEND CASES TABLE
-- Add budget tracking columns
-- ============================================
ALTER TABLE cases 
    ADD COLUMN IF NOT EXISTS budget_cap_cents INTEGER NOT NULL DEFAULT 300,
    ADD COLUMN IF NOT EXISTS budget_spent_cents INTEGER NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS budget_status TEXT NOT NULL DEFAULT 'active';

-- Add check constraint for budget_status enum
ALTER TABLE cases DROP CONSTRAINT IF EXISTS cases_budget_status_check;
ALTER TABLE cases ADD CONSTRAINT cases_budget_status_check 
    CHECK (budget_status IN ('active', 'exhausted', 'locked'));

-- ============================================
-- USAGE_LEDGER TABLE
-- Append-only cost tracking
-- ============================================
CREATE TABLE IF NOT EXISTS usage_ledger (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    case_id UUID REFERENCES cases(id) ON DELETE SET NULL,
    request_id TEXT NOT NULL,  -- idempotency key from backend
    action TEXT NOT NULL,      -- e.g. candidates_extract, tp_expand, chat_turn
    model TEXT,
    input_tokens INTEGER DEFAULT 0,
    output_tokens INTEGER DEFAULT 0,
    cost_cents INTEGER NOT NULL,
    status TEXT NOT NULL,      -- reserved | finalized | void
    meta JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    
    -- Check constraint for status
    CONSTRAINT usage_ledger_status_check CHECK (status IN ('reserved', 'finalized', 'void'))
);

-- Unique index for idempotency - prevents double-charging retries
CREATE UNIQUE INDEX IF NOT EXISTS idx_usage_ledger_idempotency 
    ON usage_ledger(user_id, request_id);

-- Additional indexes for queries
CREATE INDEX IF NOT EXISTS idx_usage_ledger_case_id ON usage_ledger(case_id);
CREATE INDEX IF NOT EXISTS idx_usage_ledger_user_id ON usage_ledger(user_id);
CREATE INDEX IF NOT EXISTS idx_usage_ledger_created_at ON usage_ledger(created_at);

-- RLS for usage_ledger
ALTER TABLE usage_ledger ENABLE ROW LEVEL SECURITY;

-- Users can only view their own ledger entries
CREATE POLICY "Users can view own usage" ON usage_ledger
    FOR SELECT USING (auth.uid() = user_id);

-- NO INSERT/UPDATE/DELETE policies for regular users
-- All modifications happen via SECURITY DEFINER functions

-- ============================================
-- SECURITY DEFINER RPC: authorize_usage
-- Must be called before any LLM operation
-- ============================================
CREATE OR REPLACE FUNCTION authorize_usage(
    p_case_id UUID,
    p_request_id TEXT,
    p_action TEXT,
    p_estimated_cost_cents INTEGER,
    p_model TEXT DEFAULT NULL,
    p_meta JSONB DEFAULT '{}'::jsonb
)
RETURNS JSONB
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_user_id UUID;
    v_case_user_id UUID;
    v_budget_cap INTEGER;
    v_budget_spent INTEGER;
    v_budget_status TEXT;
    v_wallet_balance INTEGER;
    v_ledger_id UUID;
    v_remaining_cents INTEGER;
    v_existing_ledger UUID;
BEGIN
    -- Get current user
    v_user_id := auth.uid();
    
    IF v_user_id IS NULL THEN
        RETURN jsonb_build_object('ok', false, 'error', 'Not authenticated');
    END IF;
    
    -- Validate case exists and belongs to user
    SELECT user_id, budget_cap_cents, budget_spent_cents, budget_status
    INTO v_case_user_id, v_budget_cap, v_budget_spent, v_budget_status
    FROM cases
    WHERE id = p_case_id
    FOR UPDATE;  -- Lock the row
    
    IF v_case_user_id IS NULL THEN
        RETURN jsonb_build_object('ok', false, 'error', 'Case not found');
    END IF;
    
    IF v_case_user_id != v_user_id THEN
        RETURN jsonb_build_object('ok', false, 'error', 'Access denied');
    END IF;
    
    -- Check for existing reservation with same request_id (idempotency)
    SELECT id INTO v_existing_ledger
    FROM usage_ledger
    WHERE user_id = v_user_id AND request_id = p_request_id;
    
    IF v_existing_ledger IS NOT NULL THEN
        -- Return existing ledger info for idempotent retry
        v_remaining_cents := v_budget_cap - v_budget_spent;
        RETURN jsonb_build_object(
            'ok', true,
            'ledger_id', v_existing_ledger,
            'remaining_case_cents', v_remaining_cents,
            'idempotent', true
        );
    END IF;
    
    -- Check budget status
    IF v_budget_status != 'active' THEN
        RETURN jsonb_build_object(
            'ok', false, 
            'error', 'Case budget ' || v_budget_status,
            'budget_status', v_budget_status
        );
    END IF;
    
    -- Check if estimated cost would exceed cap
    IF v_budget_spent + p_estimated_cost_cents > v_budget_cap THEN
        -- Mark case as exhausted
        UPDATE cases 
        SET budget_status = 'exhausted'
        WHERE id = p_case_id;
        
        RETURN jsonb_build_object(
            'ok', false,
            'error', 'Budget exceeded',
            'budget_spent', v_budget_spent,
            'budget_cap', v_budget_cap,
            'estimated_cost', p_estimated_cost_cents
        );
    END IF;
    
    -- Ensure profile exists for user
    INSERT INTO profiles (user_id, wallet_balance_cents)
    VALUES (v_user_id, 0)
    ON CONFLICT (user_id) DO NOTHING;
    
    -- Get wallet balance (for future use / top-ups)
    SELECT wallet_balance_cents INTO v_wallet_balance
    FROM profiles
    WHERE user_id = v_user_id;
    
    -- Insert reserved ledger entry
    INSERT INTO usage_ledger (
        user_id, case_id, request_id, action, model,
        input_tokens, output_tokens, cost_cents, status, meta
    )
    VALUES (
        v_user_id, p_case_id, p_request_id, p_action, p_model,
        0, 0, p_estimated_cost_cents, 'reserved', p_meta
    )
    RETURNING id INTO v_ledger_id;
    
    v_remaining_cents := v_budget_cap - v_budget_spent - p_estimated_cost_cents;
    
    RETURN jsonb_build_object(
        'ok', true,
        'ledger_id', v_ledger_id,
        'remaining_case_cents', v_remaining_cents,
        'estimated_cost', p_estimated_cost_cents,
        'wallet_balance', v_wallet_balance
    );
END;
$$;

-- ============================================
-- SECURITY DEFINER RPC: finalize_usage
-- Must be called after LLM operation completes
-- ============================================
CREATE OR REPLACE FUNCTION finalize_usage(
    p_request_id TEXT,
    p_input_tokens INTEGER,
    p_output_tokens INTEGER,
    p_final_cost_cents INTEGER,
    p_status TEXT DEFAULT 'finalized'
)
RETURNS JSONB
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_user_id UUID;
    v_ledger_id UUID;
    v_case_id UUID;
    v_current_status TEXT;
    v_old_cost INTEGER;
    v_budget_spent INTEGER;
    v_budget_cap INTEGER;
    v_remaining INTEGER;
BEGIN
    -- Get current user
    v_user_id := auth.uid();
    
    IF v_user_id IS NULL THEN
        RETURN jsonb_build_object('ok', false, 'error', 'Not authenticated');
    END IF;
    
    -- Validate status parameter
    IF p_status NOT IN ('finalized', 'void') THEN
        RETURN jsonb_build_object('ok', false, 'error', 'Invalid status. Must be finalized or void');
    END IF;
    
    -- Find the reserved ledger entry
    SELECT id, case_id, status, cost_cents
    INTO v_ledger_id, v_case_id, v_current_status, v_old_cost
    FROM usage_ledger
    WHERE user_id = v_user_id AND request_id = p_request_id
    FOR UPDATE;
    
    IF v_ledger_id IS NULL THEN
        RETURN jsonb_build_object('ok', false, 'error', 'Ledger entry not found');
    END IF;
    
    -- Idempotency: if already finalized, return current totals without changes
    IF v_current_status IN ('finalized', 'void') THEN
        -- Get current case budget info
        SELECT budget_spent_cents, budget_cap_cents
        INTO v_budget_spent, v_budget_cap
        FROM cases
        WHERE id = v_case_id;
        
        v_remaining := COALESCE(v_budget_cap - v_budget_spent, 0);
        
        RETURN jsonb_build_object(
            'ok', true,
            'idempotent', true,
            'status', v_current_status,
            'spent', v_budget_spent,
            'remaining', v_remaining
        );
    END IF;
    
    -- Update ledger entry
    UPDATE usage_ledger
    SET 
        input_tokens = p_input_tokens,
        output_tokens = p_output_tokens,
        cost_cents = p_final_cost_cents,
        status = p_status
    WHERE id = v_ledger_id;
    
    -- Update case budget (only for finalized, not void)
    IF p_status = 'finalized' AND v_case_id IS NOT NULL THEN
        UPDATE cases
        SET 
            budget_spent_cents = budget_spent_cents + p_final_cost_cents,
            budget_status = CASE 
                WHEN budget_spent_cents + p_final_cost_cents >= budget_cap_cents 
                THEN 'exhausted' 
                ELSE budget_status 
            END
        WHERE id = v_case_id
        RETURNING budget_spent_cents, budget_cap_cents INTO v_budget_spent, v_budget_cap;
        
        v_remaining := v_budget_cap - v_budget_spent;
    ELSE
        -- For void status, just get current totals
        SELECT budget_spent_cents, budget_cap_cents
        INTO v_budget_spent, v_budget_cap
        FROM cases
        WHERE id = v_case_id;
        
        v_remaining := COALESCE(v_budget_cap - v_budget_spent, 0);
    END IF;
    
    RETURN jsonb_build_object(
        'ok', true,
        'status', p_status,
        'spent', COALESCE(v_budget_spent, 0),
        'remaining', COALESCE(v_remaining, 0),
        'final_cost', p_final_cost_cents
    );
END;
$$;

-- ============================================
-- SECURITY DEFINER RPC: get_case_budget
-- Helper to check budget without modification
-- ============================================
CREATE OR REPLACE FUNCTION get_case_budget(p_case_id UUID)
RETURNS JSONB
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_user_id UUID;
    v_case_user_id UUID;
    v_budget_cap INTEGER;
    v_budget_spent INTEGER;
    v_budget_status TEXT;
BEGIN
    v_user_id := auth.uid();
    
    IF v_user_id IS NULL THEN
        RETURN jsonb_build_object('ok', false, 'error', 'Not authenticated');
    END IF;
    
    SELECT user_id, budget_cap_cents, budget_spent_cents, budget_status
    INTO v_case_user_id, v_budget_cap, v_budget_spent, v_budget_status
    FROM cases
    WHERE id = p_case_id;
    
    IF v_case_user_id IS NULL THEN
        RETURN jsonb_build_object('ok', false, 'error', 'Case not found');
    END IF;
    
    IF v_case_user_id != v_user_id THEN
        RETURN jsonb_build_object('ok', false, 'error', 'Access denied');
    END IF;
    
    RETURN jsonb_build_object(
        'ok', true,
        'budget_cap_cents', v_budget_cap,
        'budget_spent_cents', v_budget_spent,
        'budget_remaining_cents', v_budget_cap - v_budget_spent,
        'budget_status', v_budget_status
    );
END;
$$;

-- ============================================
-- GRANTS
-- Allow authenticated users to call RPCs
-- ============================================
GRANT EXECUTE ON FUNCTION authorize_usage(UUID, TEXT, TEXT, INTEGER, TEXT, JSONB) TO authenticated;
GRANT EXECUTE ON FUNCTION finalize_usage(TEXT, INTEGER, INTEGER, INTEGER, TEXT) TO authenticated;
GRANT EXECUTE ON FUNCTION get_case_budget(UUID) TO authenticated;

-- Service role needs full access to profiles and usage_ledger
GRANT ALL ON profiles TO service_role;
GRANT ALL ON usage_ledger TO service_role;

-- ============================================
-- Comments for documentation
-- ============================================
COMMENT ON TABLE profiles IS 'User wallet and metadata. Wallet fields only modifiable by server.';
COMMENT ON TABLE usage_ledger IS 'Append-only cost tracking. All modifications via SECURITY DEFINER functions.';
COMMENT ON COLUMN cases.budget_cap_cents IS 'Max spend per case in cents. Default 300 ($3).';
COMMENT ON COLUMN cases.budget_spent_cents IS 'Current spend. Updated only via finalize_usage RPC.';
COMMENT ON COLUMN cases.budget_status IS 'active | exhausted | locked. Only server can modify.';
COMMENT ON FUNCTION authorize_usage IS 'Reserve budget before LLM call. Returns ledger_id for finalization.';
COMMENT ON FUNCTION finalize_usage IS 'Finalize or void a reserved usage entry. Updates case budget.';
