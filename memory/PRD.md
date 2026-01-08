# Turning Point Engine - PRD

## Original Problem Statement
Build the foundational backend and data model for a system called Turning Point Engine. Phase 1: Core data model + API logic. Phase 1.5: Wallet + Per-Case Budget Cap.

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
- **Phase 1.5**: Per-case budget cap of 300 cents ($3)

## What's Been Implemented

### Phase 1 (2025-01-08)
- [x] FastAPI backend with all routers
- [x] Supabase integration (Auth + PostgreSQL + Storage)
- [x] SQL migrations with RLS policies (001, 002)
- [x] Text chunking service (~1000 tokens, 150-200 overlap)
- [x] Provider-agnostic LLM adapter (OpenAI/Anthropic/Gemini)
- [x] Automatic Equalizer (non-bypassable)
- [x] TP Candidate extraction service
- [x] All CRUD endpoints for 8 tables
- [x] Case events (append-only)

### Phase 1.5 (2025-01-08)
- [x] New `profiles` table (user_id, wallet_balance_cents)
- [x] New `usage_ledger` table (append-only cost tracking)
- [x] Extended `cases` table (budget_cap_cents=300, budget_spent_cents, budget_status)
- [x] SECURITY DEFINER RPCs: authorize_usage, finalize_usage, get_case_budget
- [x] Cost calculator service (token-based pricing per model)
- [x] Billing service (authorize→LLM→finalize pattern)
- [x] BilledLLMWrapper for enforced billing
- [x] New /api/billing/* endpoints
- [x] New /api/candidates/extract-billed endpoint
- [x] SQL migration 003_billing_phase_1_5.sql
- [x] 14/14 billing unit tests passing

### API Endpoints Implemented
- Auth: signup, signin, signout, me
- Projects: CRUD
- Artifacts: upload, list, get, activate, delete
- Chunks: list, get
- Candidates: extract, **extract-billed** (NEW), list, get, delete
- Turning Points: promote, create, list, get, delete
- Cases: CRUD (now with budget fields)
- Threads: CRUD
- Events: create, list, get
- **Billing**: summary, usage, cases/{id}/budget, authorize, finalize (NEW)

## Database Schema
9 tables with full RLS:
- `profiles` - User wallet (NEW)
- `projects` - Groups artifacts and cases
- `artifacts` - Source documents
- `artifact_chunks` - Ordered, immutable chunks
- `tp_candidates` - LLM-extracted (untrusted)
- `turning_points` - Canonical (equalized)
- `cases` - Reasoning contexts (now with budget)
- `tp_threads` - Case + TP + conclusions
- `case_events` - Append-only event log
- `usage_ledger` - Append-only cost tracking (NEW)

## Prioritized Backlog

### P0 (Critical - Completed)
- [x] Phase 1.5 billing system
- [x] Non-bypassable budget cap enforcement
- [x] SECURITY DEFINER RPCs

### P1 (High Priority - Next)
- [ ] User configures Supabase credentials
- [ ] Run SQL migrations in Supabase (001, 002, 003)
- [ ] End-to-end test with real Supabase

### P2 (Medium Priority)
- [ ] PDF extraction improvements
- [ ] Batch candidate extraction with progress
- [ ] Wallet top-up functionality

## Tech Stack
- Backend: FastAPI (Python)
- Database: Supabase (PostgreSQL + RLS)
- Auth: Supabase Auth (email/password)
- Storage: Supabase Storage
- LLM: Provider-agnostic (OpenAI default)

## Key Files
- `/app/backend/migrations/003_billing_phase_1_5.sql` - Billing schema
- `/app/backend/services/billing.py` - Billing service
- `/app/backend/services/cost_calculator.py` - Token pricing
- `/app/backend/routers/billing.py` - Billing API
- `/app/backend/tests/test_billing.py` - Billing tests
