"""
HireSignal API — entry point.

Run locally:   uvicorn app.main:app --reload
API docs:      http://localhost:8000/docs
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select

from .config import settings
from .database import SessionLocal, init_db
from .models import Job
from .routers import auth, copilot, jobs, profile, recommendations
from .services.embeddings import backend_name
from .services.indexing import ensure_embedding_backend
from .services.rag import ensure_knowledge_index
from .services.recommender import load_ranker
from .services.scam_detector import _load_model as load_scam_model

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
log = logging.getLogger("hiresignal")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    with SessionLocal() as db:
        if settings.auto_seed and not db.scalar(select(func.count(Job.id))):
            from scripts.seed import seed

            log.info("Empty database: loading sample jobs...")
            seed(db)
        ensure_embedding_backend(db)
        n = ensure_knowledge_index(db)
        if n:
            log.info("Indexed %d knowledge-base chunks for the Copilot", n)
    log.info("Ready. embeddings=%s ranker=%s scam_model=%s", backend_name(),
             "loaded" if load_ranker() else "fallback", "loaded" if load_scam_model() else "rules-only")
    yield


app = FastAPI(
    title="HireSignal API",
    description="Job platform with an explainable two-stage recommender, skill-gap roadmap, fake-job detection and a RAG Career Copilot.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(profile.router)
app.include_router(jobs.router)
app.include_router(recommendations.router)
app.include_router(copilot.router)


@app.get("/health", tags=["health"])
def health():
    return {
        "status": "ok",
        "embeddings": backend_name(),
        "ranker": "lightgbm" if load_ranker() else "fallback",
        "scam_model": "ml+rules" if load_scam_model() else "rules-only",
        "copilot_ai": "groq" if settings.groq_api_key else "basic",
    }
