"""Request/response shapes for the API (Pydantic validates all input automatically)."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ---------- Auth ----------
class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)
    full_name: str = Field(min_length=1, max_length=255)
    role: Literal["candidate", "recruiter"] = "candidate"


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    full_name: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    full_name: str
    role: str


# ---------- Candidate profile ----------
class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    skills: list[str]
    years_experience: float
    education: str
    location: str
    preferred_role: str
    has_resume: bool = False


class ProfileUpdate(BaseModel):
    skills: list[str] | None = None
    years_experience: float | None = Field(default=None, ge=0, le=50)
    education: str | None = None
    location: str | None = None
    preferred_role: str | None = None


# ---------- Jobs ----------
class JobIn(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    company: str = Field(min_length=1, max_length=255)
    location: str = ""
    remote: bool = False
    job_type: Literal["full-time", "internship"] = "full-time"
    description: str = Field(min_length=20)
    skills: list[str] = []
    min_experience: float = Field(default=0, ge=0, le=50)
    salary_min: float | None = Field(default=None, ge=0)
    salary_max: float | None = Field(default=None, ge=0)
    contact_email: str = ""
    apply_url: str = ""


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    company: str
    location: str
    remote: bool
    job_type: str
    description: str
    skills: list[str]
    min_experience: float
    salary_min: float | None
    salary_max: float | None
    contact_email: str
    apply_url: str
    posted_at: datetime
    scam_score: float
    scam_reasons: list[str]


class JobList(BaseModel):
    total: int
    items: list[JobOut]


class JDCheckOut(BaseModel):
    score: int
    suggestions: list[str]
    detected_skills: list[str]
    scam_score: float
    scam_reasons: list[str]


# ---------- Recommendations ----------
class MatchExplanation(BaseModel):
    match_percent: int
    matched_skills: list[str]
    missing_skills: list[str]
    experience_ok: bool
    location_ok: bool
    reasons: list[str]  # human-readable "why ranked here" from the model


class RecommendationOut(BaseModel):
    job: JobOut
    rank_score: float
    explanation: MatchExplanation


class SkillGapItem(BaseModel):
    skill: str
    jobs_unlocked: int  # extra jobs that become a strong match if you learn this
    demand: int  # how many relevant jobs ask for it


class SkillGapOut(BaseModel):
    current_strong_matches: int
    relevant_jobs_considered: int
    suggestions: list[SkillGapItem]


class FeedbackIn(BaseModel):
    job_id: int
    action: Literal["view", "save", "apply", "not_interested"]


class CandidateMatchOut(BaseModel):
    candidate_name: str
    candidate_email: str
    years_experience: float
    location: str
    explanation: MatchExplanation
