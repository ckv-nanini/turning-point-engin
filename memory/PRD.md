# Turning Point Engine - PRD

## Original Problem Statement
Build the foundational backend and data model for a system called Turning Point Engine. Phase 1 must include logic only - no UI, no orbs, no visualization.

## User Personas
1. **Knowledge Worker** - Uploads books/PDFs/transcripts, extracts insights
2. **Researcher** - Creates cases, applies turning points, tracks conclusions
3. **Analyst** - Reviews canonical turning points, validates claims

## Core Requirements (Static)
- Projects group multiple source artifacts and cases
- Artifacts (PDF/text/transcript) are chunked with provenance
- TP Candidates are LLM-extracted and untrusted
- Turning Points must pass through non-bypassable Equalizer
- Cases persist reasoning context across artifacts
- All events logged immutably

## What's Been Implemented (2025-01-08)

### Phase 1 Complete
- [x] FastAPI backend with all routers
- [x] Supabase integration (Auth + PostgreSQL + Storage)
- [x] SQL migrations with RLS policies
- [x] Text chunking service (~1000 tokens, 150-200 overlap)
- [x] Provider-agnostic LLM adapter (OpenAI/Anthropic/Gemini)
- [x] Automatic Equalizer (non-bypassable)
- [x] TP Candidate extraction service
- [x] All CRUD endpoints for 8 tables
- [x] Case events (append-only)
- [x] Minimal frontend shell (status display)

### API Endpoints Implemented
- Auth: signup, signin, signout, me
- Projects: CRUD
- Artifacts: upload, list, get, activate, delete
- Chunks: list, get
- Candidates: extract, list, get, delete
- Turning Points: promote, create, list, get, delete
- Cases: CRUD
- Threads: CRUD
- Events: create, list, get

## Prioritized Backlog

### P0 (Critical - Next)
- [ ] User configures Supabase credentials
- [ ] User configures LLM API key
- [ ] Run SQL migrations in Supabase

### P1 (High Priority)
- [ ] PDF extraction improvements (better page detection)
- [ ] Batch candidate extraction with progress
- [ ] Import/export canonical turning points

### P2 (Medium Priority)
- [ ] Transcript timecode parsing improvements
- [ ] Full-text search across chunks
- [ ] Case state snapshots

## Tech Stack
- Backend: FastAPI (Python)
- Database: Supabase (PostgreSQL + RLS)
- Auth: Supabase Auth (email/password)
- Storage: Supabase Storage
- LLM: Provider-agnostic (OpenAI default)

## Next Tasks
1. Configure Supabase credentials in backend/.env
2. Run SQL migrations in Supabase SQL Editor
3. Configure LLM API key for extraction features
4. Test full artifact upload and chunking flow
