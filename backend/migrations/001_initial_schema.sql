-- ============================================
-- Turning Point Engine - Database Schema
-- Phase 1: Core tables with RLS policies
-- ============================================

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ============================================
-- PROJECTS TABLE
-- Groups multiple source artifacts and cases
-- ============================================
CREATE TABLE IF NOT EXISTS projects (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    name VARCHAR(200) NOT NULL,
    description TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- RLS for projects
ALTER TABLE projects ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can view own projects" ON projects
    FOR SELECT USING (auth.uid() = user_id);

CREATE POLICY "Users can create own projects" ON projects
    FOR INSERT WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can update own projects" ON projects
    FOR UPDATE USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can delete own projects" ON projects
    FOR DELETE USING (auth.uid() = user_id);

-- Index for user queries
CREATE INDEX IF NOT EXISTS idx_projects_user_id ON projects(user_id);

-- ============================================
-- ARTIFACTS TABLE
-- Source artifacts (books, PDFs, transcripts)
-- ============================================
CREATE TABLE IF NOT EXISTS artifacts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    name VARCHAR(200) NOT NULL,
    artifact_type VARCHAR(50) NOT NULL DEFAULT 'text', -- pdf, text, transcript
    description TEXT,
    storage_path TEXT,  -- Path in Supabase Storage
    text_content TEXT,  -- Extracted/raw text content
    chunk_count INTEGER NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT FALSE, -- Only one active per project
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- RLS for artifacts
ALTER TABLE artifacts ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can view own artifacts" ON artifacts
    FOR SELECT USING (auth.uid() = user_id);

CREATE POLICY "Users can create own artifacts" ON artifacts
    FOR INSERT WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can update own artifacts" ON artifacts
    FOR UPDATE USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can delete own artifacts" ON artifacts
    FOR DELETE USING (auth.uid() = user_id);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_artifacts_project_id ON artifacts(project_id);
CREATE INDEX IF NOT EXISTS idx_artifacts_user_id ON artifacts(user_id);
CREATE INDEX IF NOT EXISTS idx_artifacts_is_active ON artifacts(project_id, is_active) WHERE is_active = TRUE;

-- ============================================
-- ARTIFACT_CHUNKS TABLE
-- Ordered, addressable, immutable chunks
-- ============================================
CREATE TABLE IF NOT EXISTS artifact_chunks (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    artifact_id UUID NOT NULL REFERENCES artifacts(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    text TEXT NOT NULL,
    token_count INTEGER NOT NULL,
    start_char INTEGER NOT NULL,
    end_char INTEGER NOT NULL,
    page_number INTEGER,  -- For PDFs
    timecode_start VARCHAR(20),  -- For transcripts (HH:MM:SS)
    timecode_end VARCHAR(20),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    
    -- Ensure unique ordering within artifact
    UNIQUE(artifact_id, chunk_index)
);

-- RLS for chunks (inherited from artifact ownership)
ALTER TABLE artifact_chunks ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can view chunks of own artifacts" ON artifact_chunks
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM artifacts 
            WHERE artifacts.id = artifact_chunks.artifact_id 
            AND artifacts.user_id = auth.uid()
        )
    );

CREATE POLICY "Users can create chunks for own artifacts" ON artifact_chunks
    FOR INSERT WITH CHECK (
        EXISTS (
            SELECT 1 FROM artifacts 
            WHERE artifacts.id = artifact_chunks.artifact_id 
            AND artifacts.user_id = auth.uid()
        )
    );

CREATE POLICY "Users can delete chunks of own artifacts" ON artifact_chunks
    FOR DELETE USING (
        EXISTS (
            SELECT 1 FROM artifacts 
            WHERE artifacts.id = artifact_chunks.artifact_id 
            AND artifacts.user_id = auth.uid()
        )
    );

-- Indexes
CREATE INDEX IF NOT EXISTS idx_chunks_artifact_id ON artifact_chunks(artifact_id);
CREATE INDEX IF NOT EXISTS idx_chunks_artifact_index ON artifact_chunks(artifact_id, chunk_index);

-- ============================================
-- TP_CANDIDATES TABLE
-- LLM-extracted candidates (UNTRUSTED)
-- Never used for reasoning, ranking, or display
-- ============================================
CREATE TABLE IF NOT EXISTS tp_candidates (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    artifact_id UUID NOT NULL REFERENCES artifacts(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    
    -- Candidate fields (may be incomplete/invalid)
    title VARCHAR(200),
    core_claim TEXT,
    mechanism_vector JSONB DEFAULT '[]'::jsonb,
    conditions JSONB DEFAULT '[]'::jsonb,
    signals JSONB DEFAULT '[]'::jsonb,
    actions JSONB DEFAULT '[]'::jsonb,
    contraindications JSONB DEFAULT '[]'::jsonb,
    confidence_band VARCHAR(20) DEFAULT 'low',
    centrality_band VARCHAR(20) DEFAULT 'edge',
    provenance JSONB,
    
    -- Metadata
    is_trusted BOOLEAN NOT NULL DEFAULT FALSE,  -- Always FALSE for candidates
    validation_errors JSONB DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- RLS for candidates
ALTER TABLE tp_candidates ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can view own candidates" ON tp_candidates
    FOR SELECT USING (auth.uid() = user_id);

CREATE POLICY "Users can create own candidates" ON tp_candidates
    FOR INSERT WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can delete own candidates" ON tp_candidates
    FOR DELETE USING (auth.uid() = user_id);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_candidates_artifact_id ON tp_candidates(artifact_id);
CREATE INDEX IF NOT EXISTS idx_candidates_user_id ON tp_candidates(user_id);

-- ============================================
-- TURNING_POINTS TABLE
-- Canonical, equalized turning points ONLY
-- ============================================
CREATE TABLE IF NOT EXISTS turning_points (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    
    -- Canonical fields (all required, validated by equalizer)
    title VARCHAR(200) NOT NULL,
    core_claim VARCHAR(500) NOT NULL,  -- Single atomic sentence
    mechanism_vector JSONB NOT NULL DEFAULT '[]'::jsonb,  -- Bounded list
    conditions JSONB NOT NULL DEFAULT '[]'::jsonb,
    signals JSONB NOT NULL DEFAULT '[]'::jsonb,
    actions JSONB NOT NULL DEFAULT '[]'::jsonb,
    contraindications JSONB NOT NULL DEFAULT '[]'::jsonb,
    confidence_band VARCHAR(20) NOT NULL CHECK (confidence_band IN ('low', 'medium', 'high')),
    centrality_band VARCHAR(20) NOT NULL CHECK (centrality_band IN ('core', 'primary', 'secondary', 'edge')),
    provenance JSONB,  -- artifact_id, supporting_chunk_ids[], origin
    
    -- Metadata
    equalized_at TIMESTAMPTZ NOT NULL,  -- When equalization passed
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- RLS for turning points
ALTER TABLE turning_points ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can view own turning points" ON turning_points
    FOR SELECT USING (auth.uid() = user_id);

CREATE POLICY "Users can create own turning points" ON turning_points
    FOR INSERT WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can update own turning points" ON turning_points
    FOR UPDATE USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can delete own turning points" ON turning_points
    FOR DELETE USING (auth.uid() = user_id);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_turning_points_user_id ON turning_points(user_id);

-- ============================================
-- CASES TABLE
-- Persistent reasoning contexts
-- ============================================
CREATE TABLE IF NOT EXISTS cases (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    name VARCHAR(200) NOT NULL,
    description TEXT,
    state_summary TEXT,  -- Freeform state summary
    state_structured JSONB,  -- Structured state data
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- RLS for cases
ALTER TABLE cases ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can view own cases" ON cases
    FOR SELECT USING (auth.uid() = user_id);

CREATE POLICY "Users can create own cases" ON cases
    FOR INSERT WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can update own cases" ON cases
    FOR UPDATE USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can delete own cases" ON cases
    FOR DELETE USING (auth.uid() = user_id);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_cases_project_id ON cases(project_id);
CREATE INDEX IF NOT EXISTS idx_cases_user_id ON cases(user_id);

-- ============================================
-- TP_THREADS TABLE
-- Turning Point + Case + Conclusions
-- ============================================
CREATE TABLE IF NOT EXISTS tp_threads (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_id UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    turning_point_id UUID NOT NULL REFERENCES turning_points(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    conclusions TEXT,  -- Freeform conclusions
    conclusions_structured JSONB,  -- Structured conclusions
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    
    -- Unique thread per case+TP combination
    UNIQUE(case_id, turning_point_id)
);

-- RLS for threads
ALTER TABLE tp_threads ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can view own threads" ON tp_threads
    FOR SELECT USING (auth.uid() = user_id);

CREATE POLICY "Users can create own threads" ON tp_threads
    FOR INSERT WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can update own threads" ON tp_threads
    FOR UPDATE USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can delete own threads" ON tp_threads
    FOR DELETE USING (auth.uid() = user_id);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_threads_case_id ON tp_threads(case_id);
CREATE INDEX IF NOT EXISTS idx_threads_turning_point_id ON tp_threads(turning_point_id);
CREATE INDEX IF NOT EXISTS idx_threads_user_id ON tp_threads(user_id);

-- ============================================
-- CASE_EVENTS TABLE
-- Append-only event log (immutable, ordered)
-- ============================================
CREATE TABLE IF NOT EXISTS case_events (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_id UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    event_type VARCHAR(50) NOT NULL,  -- tp_opened, tp_applied, case_updated, source_switched, etc.
    event_data JSONB,  -- Event-specific data
    reference_id UUID,  -- Optional reference to related entity
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- RLS for events
ALTER TABLE case_events ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can view own events" ON case_events
    FOR SELECT USING (auth.uid() = user_id);

CREATE POLICY "Users can create own events" ON case_events
    FOR INSERT WITH CHECK (auth.uid() = user_id);

-- NO UPDATE OR DELETE - events are immutable

-- Indexes
CREATE INDEX IF NOT EXISTS idx_events_case_id ON case_events(case_id);
CREATE INDEX IF NOT EXISTS idx_events_user_id ON case_events(user_id);
CREATE INDEX IF NOT EXISTS idx_events_type ON case_events(event_type);
CREATE INDEX IF NOT EXISTS idx_events_created_at ON case_events(case_id, created_at);

-- ============================================
-- STORAGE BUCKET SETUP (run separately)
-- ============================================
-- INSERT INTO storage.buckets (id, name, public)
-- VALUES ('artifacts', 'artifacts', false);

-- Storage RLS policies
-- CREATE POLICY "Users can upload to own folder" ON storage.objects
--     FOR INSERT WITH CHECK (
--         bucket_id = 'artifacts' AND
--         (storage.foldername(name))[1] = auth.uid()::text
--     );

-- CREATE POLICY "Users can view own files" ON storage.objects
--     FOR SELECT USING (
--         bucket_id = 'artifacts' AND
--         (storage.foldername(name))[1] = auth.uid()::text
--     );

-- CREATE POLICY "Users can delete own files" ON storage.objects
--     FOR DELETE USING (
--         bucket_id = 'artifacts' AND
--         (storage.foldername(name))[1] = auth.uid()::text
--     );
