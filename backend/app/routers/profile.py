from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ..auth import require_role
from ..database import get_db
from ..models import CandidateProfile, User
from ..schemas import ProfileOut, ProfileUpdate
from ..services.indexing import embed_profile
from ..services.rag import index_resume
from ..services.resume_parser import parse_resume
from ..services.skills import normalize_skills

router = APIRouter(prefix="/profile", tags=["candidate profile"])
candidate_only = require_role("candidate")
MAX_RESUME_BYTES = 5 * 1024 * 1024  # 5 MB


def _out(p: CandidateProfile) -> ProfileOut:
    return ProfileOut(skills=p.skills or [], years_experience=p.years_experience, education=p.education,
                      location=p.location, preferred_role=p.preferred_role, has_resume=bool(p.resume_text))


def get_or_create_profile(db: Session, user: User) -> CandidateProfile:
    if user.profile is None:
        p = CandidateProfile(user_id=user.id, skills=[])
        db.add(p)
        db.commit()
        db.refresh(user)
    return user.profile


@router.get("", response_model=ProfileOut)
def get_profile(user: User = Depends(candidate_only), db: Session = Depends(get_db)):
    return _out(get_or_create_profile(db, user))


@router.post("/resume", response_model=ProfileOut)
async def upload_resume(file: UploadFile = File(...), user: User = Depends(candidate_only),
                        db: Session = Depends(get_db)):
    name = (file.filename or "").lower()
    if not name.endswith((".pdf", ".txt")):
        raise HTTPException(400, "Please upload a PDF (or .txt) resume.")
    data = await file.read()
    if len(data) > MAX_RESUME_BYTES:
        raise HTTPException(400, "File is too large (max 5 MB).")
    try:
        parsed = parse_resume(data, name)
    except Exception:
        raise HTTPException(400, "Couldn't read this file. Is it a valid, non-scanned PDF?")
    if not parsed["resume_text"].strip():
        raise HTTPException(400, "No text found. Scanned/image PDFs aren't supported yet. Export your resume as a text PDF.")
    p = get_or_create_profile(db, user)
    for key, value in parsed.items():
        setattr(p, key, value)
    embed_profile(p)
    db.commit()
    index_resume(db, p)  # chunks + embeddings for the Career Copilot (RAG)
    return _out(p)


@router.put("", response_model=ProfileOut)
def update_profile(data: ProfileUpdate, user: User = Depends(candidate_only), db: Session = Depends(get_db)):
    p = get_or_create_profile(db, user)
    changes = data.model_dump(exclude_none=True)
    if "skills" in changes:
        changes["skills"] = normalize_skills(changes["skills"])
    for key, value in changes.items():
        setattr(p, key, value)
    embed_profile(p)
    db.commit()
    return _out(p)
