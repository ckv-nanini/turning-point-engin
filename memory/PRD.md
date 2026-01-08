# Turning Point Engine - PRD

## Original Problem Statement
Build the foundational backend and data model for Turning Point Engine:
- Phase 1: Core data model + API logic
- Phase 1.5: Wallet + Per-Case Budget Cap
- Phase 2: Reasoning Engines (Initial TP Selector + Suggest-Next)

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
- Per-case budget cap of 300 cents ($3)
- **Phase 2**: Deterministic reasoning engines for TP selection

## What's Been Implemented

### Phase 1 (2025-01-08)
- [x] FastAPI backend with all routers
- [x] Supabase integration (Auth + PostgreSQL + Storage)
- [x] SQL migrations with RLS policies (001, 002)
- [x] Text chunking service (~1000 tokens, 150-200 overlap)
- [x] Provider-agnostic LLM adapter
- [x] Automatic Equalizer (non-bypassable)
- [x] All CRUD endpoints for 8 tables

### Phase 1.5 (2025-01-08)
- [x] profiles table (user wallet)
- [x] usage_ledger table (append-only cost tracking)
- [x] Extended cases table (budget_cap_cents, budget_spent_cents, budget_status)
- [x] SECURITY DEFINER RPCs: authorize_usage, finalize_usage
- [x] Cost calculator service (token-based pricing)
- [x] Billing service (authorize→finalize pattern)
- [x] /api/billing/* endpoints
- [x] 14/14 billing unit tests passing

### Phase 2 (2025-01-08)
- [x] turning_points.artifact_id column (link TPs to source artifact)
- [x] cases.active_artifact_id column (track active artifact per case)
- [x] engine_runs table (audit trail with ranking_trace)
- [x] tp_links table (for cycle avoidance)
- [x] SQL migration 004_reasoning_engines.sql
- [x] Scoring service with deterministic ranking
- [x] Initial TP Selector (Engine A)
- [x] Suggest-Next TP Engine (Engine B)
- [x] POST /api/engines/initial-tp
- [x] POST /api/engines/suggest-next
- [x] GET /api/engines/runs
- [x] 21/21 engine unit tests passing

### Phase 3 - Orb World (2025-01-08) ✅ COMPLETE
#### Phase 3A: Motion & Rendering
- [x] MotionEngine.js - deterministic orbital calculations
- [x] OrbRenderer.jsx - renders orbs at computed positions
- [x] 4 orbital rings (core, primary, secondary, edge) by centrality_band
- [x] Soft angular separation within rings
- [x] requestAnimationFrame-driven animation

#### Phase 3B: Interaction Ladder + TP Overlay
- [x] Device-agnostic interaction ladder
  - Desktop hover = title tooltip
  - Mobile first tap = title tooltip (auto-dismiss ~1.8s)
  - Desktop click / mobile second tap = open TP
- [x] TitleTooltip.jsx component
- [x] TPOverlay.jsx - shows equalized TP fields only:
  - title, confidence_band, centrality_band
  - core_claim, mechanism_vector, conditions
  - signals, actions, contraindications
- [x] Expand button (stub - Phase 4 feature)

#### Phase 3C: Case Token, Satellites, Engine Wiring
- [x] CaseToken.jsx - draggable token at bottom
  - Drag-drop onto TP creates Case→TP link via /api/threads
  - Prevents duplicate links
  - Logs case_event: case_tp_linked
- [x] ActionSatellites.jsx - 3 satellites on TP selection:
  - Link ball (violet) - drag to create TP→TP link
  - Interact ball (cyan) - textbox, logs tp_interaction_submitted
  - Suggest-next ball (amber) - calls POST /api/engines/suggest-next, highlights top 3
- [x] Extended EventType enum with Phase 3 events
- [x] SourceSelector.jsx - Source switching mechanics:
  - Dropdown with available artifacts
  - On switch: clears selection, closes overlay, removes satellites
  - Updates case.active_artifact_id via PATCH /api/cases/:id
  - Calls POST /api/engines/initial-tp
  - Highlights primary suggested TP
  - Logs case_event: source_switched
  - Avoids duplicate logging (engine already logs initial_tp_suggested)

### Phase 4A - Bottom Sheet UI (2025-01-08) ✅ COMPLETE
- [x] BottomSheet.jsx component with 3 states:
  - Hidden: Sheet not visible (height: 0)
  - Peek: Partial height (280px) - shows header, badges, core_claim, hint
  - Expanded: Full height (85vh) - shows ALL equalized TP fields
- [x] Replaces Phase 3 TPOverlay
- [x] Drag handle for expand/collapse
- [x] Escape key collapses to Hidden (desktop)
- [x] Close button (X) closes sheet
- [x] "Expand Details" button transitions Peek → Expanded
- [x] "Generate Expanded Analysis" button (stub for Phase 4B)
- [x] Source switch sets sheet to Hidden (locked rule B)
- [x] All Phase 3 interactions preserved (orbs, satellites, linking, source switching)
- [x] Shows "LLM-powered expansion available in Phase 4B" message

## Critical Rules (PHASE 2)
✅ Only canonical equalized Turning Points may be used for ranking
❌ Never use tp_candidates for ranking
❌ Never create new Turning Points during ranking
❌ Never "invent" links or facts during ranking

## Database Schema
11 tables with full RLS:
- `profiles` - User wallet
- `projects` - Groups artifacts and cases
- `artifacts` - Source documents
- `artifact_chunks` - Ordered, immutable chunks
- `tp_candidates` - LLM-extracted (untrusted)
- `turning_points` - Canonical (equalized) + artifact_id
- `cases` - Reasoning contexts + active_artifact_id + budget
- `tp_threads` - Case + TP + conclusions
- `case_events` - Append-only event log
- `usage_ledger` - Append-only cost tracking
- `engine_runs` - Audit trail for reasoning engines
- `tp_links` - Explicit relationships for cycle avoidance

## Prioritized Backlog

### P0 (Completed)
- [x] Phase 1 core data model
- [x] Phase 1.5 billing system
- [x] Phase 2 reasoning engines
- [x] **Phase 3 Orb World - FULLY COMPLETE** (3A + 3B + 3C including source switching)
- [x] **Phase 4A Bottom Sheet UI - COMPLETE** (replaces TP Overlay)

### P1 (Next)
- [ ] Run all migrations (001-004) in Supabase
- [ ] End-to-end test with real data
- [ ] Phase 4B: LLM Expansion + Apply (permission-gated case reasoning)

### P2 (Medium Priority)
- [ ] Global scope optimization for suggest-next
- [ ] Advanced cycle detection
- [ ] Confidence-based filtering
- [ ] Phase 5: Visual Encoding (colors, halos, badges)
- [ ] Phase 6: Motion polish, sound, semantic zoom

## Key Files - Phase 2
- `/app/backend/migrations/004_reasoning_engines.sql`
- `/app/backend/services/scoring.py` - Deterministic scoring
- `/app/backend/services/engines.py` - Engine implementations
- `/app/backend/routers/engines.py` - API endpoints
- `/app/backend/tests/test_engines.py` - 21 unit tests

## Key Files - Phase 3
- `/app/frontend/src/components/orb-world/OrbWorld.jsx` - Main container + OrbWorldDemo
- `/app/frontend/src/components/orb-world/MotionEngine.js` - Deterministic orbital calculations
- `/app/frontend/src/components/orb-world/OrbRenderer.jsx` - Orb rendering + rings
- `/app/frontend/src/components/orb-world/TitleTooltip.jsx` - Hover tooltip
- `/app/frontend/src/components/orb-world/CaseToken.jsx` - Draggable case linking
- `/app/frontend/src/components/orb-world/ActionSatellites.jsx` - Link/Interact/Suggest satellites
- `/app/frontend/src/components/orb-world/SourceSelector.jsx` - Source switching dropdown

## Key Files - Phase 4A
- `/app/frontend/src/components/orb-world/BottomSheet.jsx` - 3-state bottom sheet (Hidden/Peek/Expanded)

## API Endpoints Summary
- Auth: signup, signin, signout, me
- Projects: CRUD
- Artifacts: upload, list, get, activate, delete
- Chunks: list, get
- Candidates: extract, extract-billed, list, get, delete
- Turning Points: promote, create, list, get, delete
- Cases: CRUD (with budget + active_artifact_id)
- Threads: CRUD
- Events: create, list, get
- Billing: summary, usage, budget, authorize, finalize
- **Engines**: initial-tp, suggest-next, runs
