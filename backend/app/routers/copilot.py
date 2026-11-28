"""Career Copilot API (RAG): Q&A, interview prep, learning plans."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..auth import require_role
from ..config import settings
from ..database import get_db
from ..models import Job, User
from ..schemas import (CopilotAnswerOut, CopilotAskIn, InterviewAnswerIn, InterviewFeedbackOut,
                       InterviewSetOut, LearnAskIn, LearningPlanOut)
from ..services import copilot
from ..services.llm import llm_available
from .profile import get_or_create_profile

router = APIRouter(prefix="/copilot", tags=["career copilot (RAG)"])
candidate_only = require_role("candidate")


def _job_or_404(db: Session, job_id: int) -> Job:
    job = db.get(Job, job_id)
    if not job or not job.is_active:
        raise HTTPException(404, "Job not found.")
    return job


@router.get("/status")
def status():
    """Tells the frontend whether the AI writer (Groq) is switched on."""
    return {"ai_enabled": llm_available(), "model": settings.groq_model if llm_available() else None}


@router.post("/ask", response_model=CopilotAnswerOut)
def ask(data: CopilotAskIn, user: User = Depends(candidate_only), db: Session = Depends(get_db)):
    copilot.check_rate_limit(user.id)
    job = _job_or_404(db, data.job_id) if data.job_id else None
    history = [t.model_dump() for t in data.history]
    return copilot.ask(db, get_or_create_profile(db, user), data.question, job, history)


@router.get("/interview/{job_id}", response_model=InterviewSetOut)
def interview(job_id: int, n: int = 6, user: User = Depends(candidate_only), db: Session = Depends(get_db)):
    copilot.check_rate_limit(user.id)
    return copilot.interview_questions(db, get_or_create_profile(db, user), _job_or_404(db, job_id), n=max(3, min(n, 10)))


@router.post("/interview/{job_id}/feedback", response_model=InterviewFeedbackOut)
def interview_feedback(job_id: int, data: InterviewAnswerIn, user: User = Depends(candidate_only),
                       db: Session = Depends(get_db)):
    copilot.check_rate_limit(user.id)
    return copilot.interview_feedback(db, get_or_create_profile(db, user), _job_or_404(db, job_id),
                                      data.question, data.answer)


@router.get("/learning-plan", response_model=LearningPlanOut)
def learning_plan(skills: str = "", user: User = Depends(candidate_only), db: Session = Depends(get_db)):
    chosen = [s.strip() for s in skills.split(",") if s.strip()] or None
    return copilot.learning_plan(db, get_or_create_profile(db, user), chosen)


@router.post("/learn/ask", response_model=CopilotAnswerOut)
def learn_ask(data: LearnAskIn, user: User = Depends(candidate_only), db: Session = Depends(get_db)):
    copilot.check_rate_limit(user.id)
    return copilot.learn_ask(db, get_or_create_profile(db, user), data.skill, data.question)
