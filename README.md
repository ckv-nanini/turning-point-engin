# Turning Point Engine - Phase 1

Backend API and data model for the Turning Point reasoning system.

## Overview

Phase 1 implements the foundational backend with:
- **Core Data Model**: Projects, Artifacts, Chunks, TP Candidates, Turning Points, Cases, Threads, Events
- **Automatic Equalizer**: Non-bypassable validation layer for canonical Turning Points
- **Text Chunking**: ~1000 token chunks with 150-200 token overlap, preserving page/timecode provenance
- **Provider-Agnostic LLM Adapter**: Swappable between OpenAI, Anthropic, and Gemini
- **Supabase Integration**: Auth, PostgreSQL with RLS, Storage

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        API Layer (FastAPI)                       │
├────────────┬────────────┬────────────┬────────────┬─────────────┤
│   Auth     │  Projects  │  Artifacts │   Cases    │   Events    │
│   Router   │   Router   │   Router   │   Router   │   Router    │
├────────────┴────────────┴────────────┴────────────┴─────────────┤
│                      Service Layer                               │
├──────────┬──────────┬──────────┬──────────┬─────────────────────┤
│  Auth    │ Chunker  │ LLM      │Equalizer │ Extractor           │
│ Service  │ Service  │ Adapter  │ (CRITICAL)│ Service             │
├──────────┴──────────┴──────────┴──────────┴─────────────────────┤
│                   Supabase (PostgreSQL + RLS)                    │
└─────────────────────────────────────────────────────────────────┘
```

## Setup

### 1. Supabase Project

1. Create a project at [database.new](https://database.new)
2. Go to Settings > API to get your keys
3. Run the SQL migrations in your Supabase SQL Editor:
   - `/app/backend/migrations/001_initial_schema.sql`
   - `/app/backend/migrations/002_storage_setup.sql`

### 2. Environment Variables

Edit `/app/backend/.env`:

```env
# Supabase (required)
NEXT_PUBLIC_SUPABASE_URL=https://your-project.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=your-anon-key
SUPABASE_SERVICE_ROLE_KEY=your-service-role-key

# LLM (optional, for extraction features)
LLM_PROVIDER=openai          # or anthropic, gemini
LLM_MODEL=gpt-4o             # or claude-sonnet-4-5, gemini-2.0-flash
LLM_API_KEY=your-api-key

# Chunking (defaults shown)
CHUNK_SIZE_TOKENS=1000
CHUNK_OVERLAP_TOKENS=175

# Storage
STORAGE_BUCKET=artifacts
```

### 3. Restart Backend

```bash
sudo supervisorctl restart backend
```

## API Endpoints

### Authentication
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/auth/signup` | Register with email/password |
| POST | `/api/auth/signin` | Sign in, get JWT |
| POST | `/api/auth/signout` | Sign out |
| GET | `/api/auth/me` | Get current user |

### Projects
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/projects` | Create project |
| GET | `/api/projects` | List projects |
| GET | `/api/projects/{id}` | Get project |
| PATCH | `/api/projects/{id}` | Update project |
| DELETE | `/api/projects/{id}` | Delete project |

### Artifacts
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/artifacts/upload` | Upload PDF/text |
| GET | `/api/artifacts` | List artifacts |
| GET | `/api/artifacts/{id}` | Get artifact |
| POST | `/api/artifacts/{id}/activate` | Set as active |
| DELETE | `/api/artifacts/{id}` | Delete artifact |

### Chunks
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/chunks?artifact_id=` | List chunks |
| GET | `/api/chunks/{id}` | Get chunk |

### TP Candidates
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/candidates/extract` | Extract from artifact |
| GET | `/api/candidates` | List candidates |
| GET | `/api/candidates/{id}` | Get candidate |
| DELETE | `/api/candidates/{id}` | Delete candidate |

### Turning Points
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/turning-points/promote` | Promote candidate |
| POST | `/api/turning-points` | Create directly |
| GET | `/api/turning-points` | List turning points |
| GET | `/api/turning-points/{id}` | Get turning point |
| DELETE | `/api/turning-points/{id}` | Delete turning point |

### Cases
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/cases` | Create case |
| GET | `/api/cases` | List cases |
| GET | `/api/cases/{id}` | Get case |
| PATCH | `/api/cases/{id}` | Update case |
| DELETE | `/api/cases/{id}` | Delete case |

### TP Threads
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/threads` | Create thread |
| GET | `/api/threads` | List threads |
| GET | `/api/threads/{id}` | Get thread |
| PATCH | `/api/threads/{id}` | Update conclusions |
| DELETE | `/api/threads/{id}` | Delete thread |

### Case Events (Append-Only)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/events` | Log event |
| GET | `/api/events?case_id=` | List events |
| GET | `/api/events/{id}` | Get event |

## Core Concepts

### Canonical Turning Point Schema

```json
{
  "title": "string (required, max 200 chars)",
  "core_claim": "string (required, single atomic sentence, max 500 chars)",
  "mechanism_vector": ["string array, max 10 items"],
  "conditions": ["string array, max 20 items"],
  "signals": ["string array, max 20 items"],
  "actions": ["string array, max 20 items"],
  "contraindications": ["string array, max 20 items"],
  "confidence_band": "low | medium | high",
  "centrality_band": "core | primary | secondary | edge",
  "provenance": {
    "artifact_id": "uuid",
    "supporting_chunk_ids": ["uuid array"],
    "origin": "pdf | notebook | manual"
  }
}
```

### Automatic Equalizer

**CRITICAL**: No Turning Point can exist without passing through the equalizer.

```
Promotion = equalize → validate → persist
```

The equalizer:
1. Converts raw input to canonical schema
2. Validates all required fields
3. Enforces bounds on list sizes
4. Validates `core_claim` is single atomic sentence
5. Rejects invalid promotions with detailed errors

### TP Candidates vs Turning Points

| TP Candidates | Turning Points |
|---------------|----------------|
| LLM-extracted | Equalized |
| Untrusted | Canonical |
| May be incomplete | Fully validated |
| Never used for reasoning | Safe for reasoning |

## Database Schema

8 tables with full RLS:
- `projects` - Groups artifacts and cases
- `artifacts` - Source documents (PDF, text, transcript)
- `artifact_chunks` - Ordered, addressable, immutable chunks
- `tp_candidates` - LLM-extracted (untrusted)
- `turning_points` - Canonical (equalized)
- `cases` - Persistent reasoning contexts
- `tp_threads` - Case + TP + conclusions
- `case_events` - Append-only event log

## LLM Provider Configuration

Swap providers without code changes:

```env
# OpenAI (default)
LLM_PROVIDER=openai
LLM_MODEL=gpt-4o

# Anthropic
LLM_PROVIDER=anthropic
LLM_MODEL=claude-sonnet-4-5-20250929

# Gemini
LLM_PROVIDER=gemini
LLM_MODEL=gemini-2.0-flash
```

## Phase 1 Constraints

- No UI metaphors
- No visualization logic
- No orb logic
- No animation logic
- No suggestion engines

This phase is stable, boring, and correct.
