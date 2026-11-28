from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..auth import require_role
from ..database import get_db
from ..models import Job, User
from ..schemas import CandidateMatchOut, JDCheckOut, JobIn, JobList, JobOut
from ..services.indexing import prepare_job
from ..services.jd_quality import jd_quality
from ..services.rag import index_job
from ..services.recommender import shortlist

router = APIRouter(prefix="/jobs", tags=["jobs"])
recruiter_only = require_role("recruiter")


@router.get("", response_model=JobList)
def search_jobs(
    q: str = "", location: str = "", remote: bool | None = None, job_type: str = "",
    hide_scams: bool = False, page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Keyword search over title / company / description, with filters."""
    stmt = select(Job).where(Job.is_active.is_(True))
    for word in q.split()[:6]:
        like = f"%{word}%"
        stmt = stmt.where(or_(Job.title.ilike(like), Job.company.ilike(like), Job.description.ilike(like)))
    if location:
        stmt = stmt.where(Job.location.ilike(f"%{location}%"))
    if remote is not None:
        stmt = stmt.where(Job.remote.is_(remote))
    if job_type:
        stmt = stmt.where(Job.job_type == job_type)
    if hide_scams:
        stmt = stmt.where(Job.scam_score < 0.5)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    items = db.scalars(stmt.order_by(Job.posted_at.desc()).offset((page - 1) * size).limit(size)).all()
    return JobList(total=total or 0, items=items)


@router.get("/mine", response_model=list[JobOut])
def my_jobs(user: User = Depends(recruiter_only), db: Session = Depends(get_db)):
    return db.scalars(select(Job).where(Job.recruiter_id == user.id).order_by(Job.posted_at.desc())).all()


@router.post("/check", response_model=JDCheckOut)
def check_job_description(data: JobIn, user: User = Depends(recruiter_only)):
    """Preview: JD quality score + scam check, before publishing."""
    job = prepare_job(Job(**data.model_dump()), embed=False)
    score, tips = jd_quality(data.description, job.skills, data.salary_min, data.salary_max,
                             data.min_experience, data.location, data.remote)
    return JDCheckOut(score=score, suggestions=tips, detected_skills=job.skills,
                      scam_score=job.scam_score, scam_reasons=job.scam_reasons)


@router.post("", response_model=JobOut, status_code=201)
def create_job(data: JobIn, user: User = Depends(recruiter_only), db: Session = Depends(get_db)):
    job = prepare_job(Job(**data.model_dump(), recruiter_id=user.id))
    db.add(job)
    db.commit()
    index_job(db, job)  # chunks for the Career Copilot (RAG)
    return job


@router.get("/{job_id}", response_model=JobOut)
def get_job(job_id: int, db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if not job or not job.is_active:
        raise HTTPException(404, "Job not found.")
    return job


@router.delete("/{job_id}", status_code=204)
def delete_job(job_id: int, user: User = Depends(recruiter_only), db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if not job or job.recruiter_id != user.id:
        raise HTTPException(404, "Job not found.")
    job.is_active = False  # soft delete keeps interaction history for model training
    db.commit()


@router.get("/{job_id}/shortlist", response_model=list[CandidateMatchOut])
def job_shortlist(job_id: int, user: User = Depends(recruiter_only), db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if not job or job.recruiter_id != user.id:
        raise HTTPException(404, "Job not found.")
    return shortlist(db, job)
