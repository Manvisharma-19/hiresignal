from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..auth import require_role
from ..database import get_db
from ..models import Interaction, Job, User
from ..schemas import FeedbackIn, RecommendationOut, SkillGapOut
from ..services import recommender
from ..services.llm import explain_match
from .profile import get_or_create_profile

router = APIRouter(prefix="/recommendations", tags=["recommendations"])
candidate_only = require_role("candidate")


def _profile_or_400(db: Session, user: User):
    p = get_or_create_profile(db, user)
    if p.embedding is None:
        raise HTTPException(400, "Upload your resume (or add skills) first to get recommendations.")
    return p


@router.get("", response_model=list[RecommendationOut])
def get_recommendations(limit: int = 20, hide_scams: bool = False,
                        user: User = Depends(candidate_only), db: Session = Depends(get_db)):
    return recommender.recommend(db, _profile_or_400(db, user), top_k=min(limit, 50), hide_scams=hide_scams)


@router.get("/skill-gap", response_model=SkillGapOut)
def get_skill_gap(user: User = Depends(candidate_only), db: Session = Depends(get_db)):
    return recommender.skill_gap(db, _profile_or_400(db, user))


@router.get("/{job_id}/explain")
def explain(job_id: int, user: User = Depends(candidate_only), db: Session = Depends(get_db)):
    """A friendly paragraph about one match (uses Groq if a key is set, else a template)."""
    p = _profile_or_400(db, user)
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(404, "Job not found.")
    f = recommender.compute_features(p.skills or [], p.years_experience, p.location,
                                     p.preferred_role, p.embedding, job)
    _, reasons = recommender.score_with_reasons([f])
    exp = recommender.build_explanation(f, p.skills or [], job, reasons[0])
    return {"text": explain_match(job.title, job.company, job.description, exp), "explanation": exp}


@router.post("/feedback", status_code=201)
def feedback(data: FeedbackIn, user: User = Depends(candidate_only), db: Session = Depends(get_db)):
    """Log view/save/apply/not_interested. This data retrains the ranker later."""
    job = db.get(Job, data.job_id)
    if not job:
        raise HTTPException(404, "Job not found.")
    db.add(Interaction(user_id=user.id, job_id=job.id, action=data.action))
    if data.action in ("save", "apply"):
        job.popularity = (job.popularity or 0) + 1
    db.commit()
    return {"ok": True}
