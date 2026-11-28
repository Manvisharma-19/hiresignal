"""Keeps the computed fields (skills, embeddings, scam score) of jobs/profiles up to date."""
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import AppMeta, CandidateProfile, DocChunk, Job
from .embeddings import backend_name, embed_texts, job_text, profile_text
from .scam_detector import scam_check
from .skills import extract_skills, normalize_skills

log = logging.getLogger(__name__)


def prepare_job(job: Job, embed: bool = True) -> Job:
    """Normalize skills, add skills found in the description, compute embedding + scam score."""
    skills = set(normalize_skills(job.skills or []))
    skills |= set(extract_skills(f"{job.title}\n{job.description}"))
    job.skills = sorted(skills)
    job.scam_score, job.scam_reasons = scam_check(
        job.title, job.company, job.description, job.contact_email,
        job.salary_max, job.job_type, job.min_experience,
    )
    if embed:
        job.embedding = embed_texts([job_text(job.title, job.skills, job.description)])[0]
    return job


def embed_profile(profile: CandidateProfile) -> None:
    profile.embedding = embed_texts(
        [profile_text(profile.preferred_role, profile.skills or [], profile.resume_text or "")]
    )[0]


def reembed_all(db: Session, batch: int = 64) -> int:
    """Recompute every embedding (needed if you switch EMBEDDING_BACKEND)."""
    jobs = db.scalars(select(Job)).all()
    for i in range(0, len(jobs), batch):
        chunk = jobs[i:i + batch]
        vecs = embed_texts([job_text(j.title, j.skills or [], j.description) for j in chunk])
        for j, v in zip(chunk, vecs):
            j.embedding = v
    for p in db.scalars(select(CandidateProfile)).all():
        embed_profile(p)
    chunks = db.scalars(select(DocChunk)).all()  # Copilot (RAG) chunks
    for i in range(0, len(chunks), batch):
        part = chunks[i:i + batch]
        for c, v in zip(part, embed_texts([f"{c.title} - {c.section}\n{c.text}" for c in part])):
            c.embedding = v
    db.commit()
    return len(jobs)


def ensure_embedding_backend(db: Session) -> None:
    """If the embedding backend changed since last start, re-embed everything automatically."""
    current = backend_name()
    meta = db.get(AppMeta, "embedding_backend")
    if meta is None:
        db.add(AppMeta(key="embedding_backend", value=current))
        db.commit()
        return
    if meta.value != current:
        log.info("Embedding backend changed %s -> %s, re-embedding all data...", meta.value, current)
        n = reembed_all(db)
        meta.value = current
        db.commit()
        log.info("Re-embedded %d jobs", n)
