-- ============================================
-- Phase 2: Reasoning Engines Schema
-- Initial TP Selector + Suggest-Next Engine
-- ============================================

-- ============================================
-- EXTEND TURNING_POINTS TABLE
-- Link equalized TPs to their source artifact
-- ============================================
ALTER TABLE turning_points 
    ADD COLUMN IF NOT EXISTS artifact_id UUID REFERENCES artifacts(id) ON DELETE SET NULL;

-- Index for artifact-scoped queries
CREATE INDEX IF NOT EXISTS idx_turning_points_artifact_id ON turning_points(artifact_id);

-- ============================================
-- EXTEND CASES TABLE
-- Track active artifact for scoped reasoning
-- ============================================
ALTER TABLE cases 
    ADD COLUMN IF NOT EXISTS active_artifact_id UUID REFERENCES artifacts(id) ON DELETE SET NULL;

-- ============================================
-- ENGINE_RUNS TABLE
-- Audit trail for all engine executions
-- Stores ranking_trace for reproducibility
-- ============================================
CREATE TABLE IF NOT EXISTS engine_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    artifact_id UUID REFERENCES artifacts(id) ON DELETE SET NULL,
    engine TEXT NOT NULL CHECK (engine IN ('initial_tp', 'suggest_next')),
    input JSONB NOT NULL,
    output JSONB NOT NULL,
    ranking_trace JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- RLS for engine_runs
ALTER TABLE engine_runs ENABLE ROW LEVEL SECURITY;

-- Users can read their own engine runs (via case ownership)
CREATE POLICY "Users can view own engine runs" ON engine_runs
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM cases 
            WHERE cases.id = engine_runs.case_id 
            AND cases.user_id = auth.uid()
        )
    );

-- NO INSERT/UPDATE/DELETE policies for regular users
-- Only service role/backend can insert (bypasses RLS)

-- Indexes for queries
CREATE INDEX IF NOT EXISTS idx_engine_runs_case_id ON engine_runs(case_id);
CREATE INDEX IF NOT EXISTS idx_engine_runs_artifact_id ON engine_runs(artifact_id);
CREATE INDEX IF NOT EXISTS idx_engine_runs_engine ON engine_runs(engine);
CREATE INDEX IF NOT EXISTS idx_engine_runs_created_at ON engine_runs(created_at);

-- ============================================
-- TP_LINKS TABLE (Optional - for cycle avoidance)
-- Track explicit relationships between TPs
-- ============================================
CREATE TABLE IF NOT EXISTS tp_links (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    from_turning_point_id UUID NOT NULL REFERENCES turning_points(id) ON DELETE CASCADE,
    to_turning_point_id UUID NOT NULL REFERENCES turning_points(id) ON DELETE CASCADE,
    link_type TEXT NOT NULL DEFAULT 'related', -- related, follows, contradicts, etc.
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    
    -- Prevent duplicate links
    UNIQUE(from_turning_point_id, to_turning_point_id)
);

-- RLS for tp_links
ALTER TABLE tp_links ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can view own tp_links" ON tp_links
    FOR SELECT USING (auth.uid() = user_id);

CREATE POLICY "Users can create own tp_links" ON tp_links
    FOR INSERT WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can delete own tp_links" ON tp_links
    FOR DELETE USING (auth.uid() = user_id);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_tp_links_from ON tp_links(from_turning_point_id);
CREATE INDEX IF NOT EXISTS idx_tp_links_to ON tp_links(to_turning_point_id);
CREATE INDEX IF NOT EXISTS idx_tp_links_user_id ON tp_links(user_id);

-- ============================================
-- COMMENTS
-- ============================================
COMMENT ON COLUMN turning_points.artifact_id IS 'Source artifact for scoped reasoning. NULL for manually created TPs.';
COMMENT ON COLUMN cases.active_artifact_id IS 'Currently active artifact for this case. Used by reasoning engines.';
COMMENT ON TABLE engine_runs IS 'Audit trail for all engine executions. Stores full ranking_trace for reproducibility.';
COMMENT ON TABLE tp_links IS 'Explicit relationships between turning points for cycle avoidance.';
