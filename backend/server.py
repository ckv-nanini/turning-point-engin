"""
Turning Point Engine - FastAPI Backend
Phase 2: Reasoning Engines (Initial TP Selector + Suggest-Next)
"""
from fastapi import FastAPI
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
import os
import logging
from pathlib import Path

# Load environment variables
ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# Import routers
from routers.auth import router as auth_router
from routers.projects import router as projects_router
from routers.artifacts import router as artifacts_router
from routers.chunks import router as chunks_router
from routers.candidates import router as candidates_router
from routers.turning_points import router as turning_points_router
from routers.cases import router as cases_router
from routers.threads import router as threads_router
from routers.events import router as events_router
from routers.billing import router as billing_router
from routers.engines import router as engines_router

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="Turning Point Engine",
    description="Backend API for the Turning Point reasoning system",
    version="2.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include all routers with /api prefix
app.include_router(auth_router, prefix="/api")
app.include_router(projects_router, prefix="/api")
app.include_router(artifacts_router, prefix="/api")
app.include_router(chunks_router, prefix="/api")
app.include_router(candidates_router, prefix="/api")
app.include_router(turning_points_router, prefix="/api")
app.include_router(cases_router, prefix="/api")
app.include_router(threads_router, prefix="/api")
app.include_router(events_router, prefix="/api")
app.include_router(billing_router, prefix="/api")
app.include_router(engines_router, prefix="/api")


@app.get("/api")
async def root():
    """API root endpoint"""
    return {
        "name": "Turning Point Engine",
        "version": "2.0.0",
        "phase": "2",
        "features": {
            "billing_enabled": True,
            "default_budget_cap_cents": 300,
            "reasoning_engines": ["initial_tp", "suggest_next"]
        },
        "endpoints": {
            "auth": "/api/auth",
            "projects": "/api/projects",
            "artifacts": "/api/artifacts",
            "chunks": "/api/chunks",
            "candidates": "/api/candidates",
            "turning_points": "/api/turning-points",
            "cases": "/api/cases",
            "threads": "/api/threads",
            "events": "/api/events",
            "billing": "/api/billing",
            "engines": "/api/engines"
        }
    }


@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    from config import settings
    
    supabase_configured = bool(
        settings.SUPABASE_URL and 
        settings.SUPABASE_ANON_KEY and 
        settings.SUPABASE_SERVICE_ROLE_KEY
    )
    
    llm_configured = bool(settings.LLM_API_KEY)
    
    return {
        "status": "healthy",
        "phase": "2",
        "supabase_configured": supabase_configured,
        "llm_configured": llm_configured,
        "llm_provider": settings.LLM_PROVIDER,
        "llm_model": settings.LLM_MODEL,
        "billing_enabled": True,
        "default_budget_cap_cents": 300,
        "reasoning_engines": {
            "initial_tp": "POST /api/engines/initial-tp",
            "suggest_next": "POST /api/engines/suggest-next"
        }
    }


@app.on_event("startup")
async def startup_event():
    """Startup event handler"""
    from config import settings
    
    logger.info("Starting Turning Point Engine v2.0...")
    logger.info(f"Supabase URL configured: {bool(settings.SUPABASE_URL)}")
    logger.info(f"LLM Provider: {settings.LLM_PROVIDER}")
    logger.info(f"LLM Model: {settings.LLM_MODEL}")
    logger.info("Billing enabled: default 300 cents per case")
    logger.info("Reasoning Engines: initial_tp, suggest_next")
    
    # Warn if critical config missing
    if not settings.SUPABASE_URL:
        logger.warning("NEXT_PUBLIC_SUPABASE_URL not configured")
    if not settings.SUPABASE_ANON_KEY:
        logger.warning("NEXT_PUBLIC_SUPABASE_ANON_KEY not configured")
    if not settings.SUPABASE_SERVICE_ROLE_KEY:
        logger.warning("SUPABASE_SERVICE_ROLE_KEY not configured")
    if not settings.LLM_API_KEY:
        logger.warning("LLM_API_KEY not configured - extraction features will fail")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
