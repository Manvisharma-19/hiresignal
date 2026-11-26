"""
The two-stage recommender (the heart of HireSignal).

STAGE 1 — Retrieval (fast, finds ~200 candidates out of all jobs):
    a) semantic search: jobs whose embedding is closest to your profile embedding
       (pgvector does this inside PostgreSQL; on SQLite we use NumPy)
    b) skill search: jobs that share the most skills with you
    Both lists are merged with Reciprocal Rank Fusion (RRF).

STAGE 2 — Ranking (smart, orders those 200):
    For every (you, job) pair we compute features (skill coverage, similarity, experience gap ...)
    and a LightGBM "LambdaRank" model scores them. LambdaRank is trained to put the
    most relevant jobs at the very top (it optimizes NDCG).

EXPLANATIONS:
    - match % and matched/missing skills are plain, honest arithmetic
    - "reasons" come from the model's SHAP values (LightGBM gives them via pred_contrib=True)
"""
import json
import logging
import math
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

import numpy as np
from rapidfuzz import fuzz
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from ..config import settings
from ..models import CandidateProfile, Interaction, Job
from .embeddings import cosine

log = logging.getLogger(__name__)
RANKER_PATH = Path(__file__).resolve().parents[2] / "ml_models" / "ranker.txt"
RANKER_META_PATH = RANKER_PATH.with_name("ranker_meta.json")

FEATURES = [
    "skill_coverage",    # share of the job's skills you have (0..1)
    "skill_jaccard",     # overlap / union of both skill sets
    "semantic_sim",      # embedding cosine similarity
    "exp_gap",           # your years - required years (clipped to -5..5)
    "exp_ok",            # 1 if you meet the minimum experience
    "location_fit",      # 1 remote or same city, 0.5 unknown, 0 different city
    "title_fit",         # fuzzy match between your preferred role and job title
    "recency",           # 1 = posted today, 0 = 60+ days old
    "popularity",        # log of how many people interacted with it
    "user_affinity",     # similarity to jobs you saved/applied to before
]

# Human-readable text for SHAP reasons: (when helping, when hurting)
FEATURE_TEXT = {
    "skill_coverage": ("You have most of the required skills", "You're missing several required skills"),
    "skill_jaccard": ("Your skill set closely overlaps this role", "Your skill set only partly overlaps"),
    "semantic_sim": ("Your profile is very similar to this role", "Your profile is quite different from this role"),
    "exp_gap": ("Your experience level fits well", "Requires more experience than you have"),
    "exp_ok": ("You meet the experience requirement", "You don't meet the experience requirement yet"),
    "location_fit": ("Location works for you (same city or remote)", "Job is in a different city"),
    "title_fit": ("Job title matches the role you want", "Job title differs from your preferred role"),
    "recency": ("Posted recently", "Posting is a bit old"),
    "popularity": ("Popular with other candidates", "Fewer candidates interacted with it"),
    "user_affinity": ("Similar to jobs you saved or applied to", "Different from jobs you usually like"),
}


# ---------------------------------------------------------------- features
def _same_city(a: str, b: str) -> bool:
    return bool(a and b) and fuzz.partial_ratio(a.lower(), b.lower()) >= 90


def compute_features(
    cand_skills: list[str], cand_years: float, cand_location: str, cand_role: str, cand_emb,
    job: Job, affinity_vec=None, now: datetime | None = None,
) -> dict:
    cs, js = set(cand_skills), set(job.skills or [])
    overlap = cs & js
    coverage = len(overlap) / len(js) if js else 0.5
    jaccard = len(overlap) / len(cs | js) if (cs | js) else 0.0
    if job.remote or _same_city(cand_location, job.location):
        loc = 1.0
    elif not cand_location or not job.location:
        loc = 0.5
    else:
        loc = 0.0
    now = now or datetime.now(timezone.utc)
    posted = job.posted_at if job.posted_at.tzinfo else job.posted_at.replace(tzinfo=timezone.utc)
    age_days = max(0.0, (now - posted).total_seconds() / 86400)
    return {
        "skill_coverage": coverage,
        "skill_jaccard": jaccard,
        "semantic_sim": cosine(cand_emb, job.embedding),
        "exp_gap": max(-5.0, min(5.0, cand_years - job.min_experience)),
        "exp_ok": 1.0 if cand_years >= job.min_experience else 0.0,
        "location_fit": loc,
        "title_fit": fuzz.token_set_ratio(cand_role.lower(), job.title.lower()) / 100 if cand_role else 0.5,
        "recency": max(0.0, 1 - age_days / 60),
        "popularity": math.log1p(job.popularity or 0),
        "user_affinity": cosine(affinity_vec, job.embedding) if affinity_vec is not None else 0.0,
    }


def fallback_score(f: dict) -> float:
    """Hand-tuned score used if the trained model file is missing."""
    return (0.40 * f["skill_coverage"] + 0.25 * f["semantic_sim"] + 0.10 * f["exp_ok"]
            + 0.08 * f["location_fit"] + 0.07 * f["title_fit"] + 0.05 * f["recency"]
            + 0.05 * f["user_affinity"])


def match_percent(f: dict) -> int:
    """The % shown to users: simple and explainable on purpose."""
    sem = max(0.0, min(1.0, (f["semantic_sim"] - 0.2) / 0.6))  # stretch cosine to 0..1
    raw = 0.6 * f["skill_coverage"] + 0.25 * sem + 0.15 * f["exp_ok"]
    return int(round(100 * raw))


# ---------------------------------------------------------------- ranker
@lru_cache(maxsize=1)
def load_ranker():
    """Loads ml_models/ranker.txt, but only if it was trained with the SAME embedding backend
    we're using now (similarity numbers from different backends aren't comparable)."""
    if not RANKER_PATH.exists():
        return None
    from .embeddings import backend_name

    try:
        meta = json.loads(RANKER_META_PATH.read_text()) if RANKER_META_PATH.exists() else {}
        if meta.get("embedding_backend") not in (None, backend_name()):
            log.warning("Ranker was trained with '%s' embeddings but app uses '%s'. Using fallback scoring. "
                        "Re-run: python -m scripts.train_ranker", meta.get("embedding_backend"), backend_name())
            return None
        import lightgbm as lgb

        return lgb.Booster(model_file=str(RANKER_PATH))
    except Exception as e:
        log.warning("Could not load ranker: %s", e)
    return None


def score_with_reasons(feature_rows: list[dict]) -> tuple[list[float], list[list[str]]]:
    """Scores + top SHAP reasons for each row."""
    if not feature_rows:
        return [], []
    X = np.array([[r[name] for name in FEATURES] for r in feature_rows], dtype=np.float64)
    booster = load_ranker()
    if booster is None:
        scores = [fallback_score(r) for r in feature_rows]
        # without a model, approximate "reasons" with each feature's weighted contribution
        reasons = [_reasons_from_contrib({k: r[k] - 0.5 for k in ("skill_coverage", "semantic_sim", "location_fit")}) for r in feature_rows]
        return scores, reasons
    scores = booster.predict(X).tolist()
    contrib = booster.predict(X, pred_contrib=True)  # SHAP values; last column = base value
    reasons = [_reasons_from_contrib(dict(zip(FEATURES, row[:-1]))) for row in contrib]
    return scores, reasons


def _reasons_from_contrib(contrib: dict) -> list[str]:
    ranked = sorted(contrib.items(), key=lambda kv: abs(kv[1]), reverse=True)
    out = []
    for name, value in ranked[:3]:
        if abs(value) < 1e-3:
            continue
        good, bad = FEATURE_TEXT[name]
        out.append(("✓ " + good) if value > 0 else ("✗ " + bad))
    return out


# ---------------------------------------------------------------- retrieval
def _rrf(*ranked_id_lists: list[int], k: int = 60) -> list[int]:
    scores: dict[int, float] = {}
    for ids in ranked_id_lists:
        for rank, job_id in enumerate(ids):
            scores[job_id] = scores.get(job_id, 0.0) + 1.0 / (k + rank + 1)
    return [j for j, _ in sorted(scores.items(), key=lambda kv: kv[1], reverse=True)]


def retrieve_candidates(db: Session, cand_emb, cand_skills: list[str], limit: int = 200,
                        exclude_ids: set[int] | None = None) -> list[Job]:
    exclude_ids = exclude_ids or set()
    jobs = db.scalars(select(Job).where(Job.is_active.is_(True))).all()
    by_id = {j.id: j for j in jobs if j.id not in exclude_ids}
    if not by_id:
        return []

    # a) semantic retrieval
    semantic_ids: list[int] = []
    if cand_emb is not None:
        if settings.is_postgres:
            vec = "[" + ",".join(f"{x:.6f}" for x in cand_emb) + "]"
            rows = db.execute(
                text("SELECT id FROM jobs WHERE is_active AND embedding IS NOT NULL "
                     "ORDER BY embedding <=> CAST(:q AS vector) LIMIT :k"),
                {"q": vec, "k": limit},
            ).all()
            semantic_ids = [r[0] for r in rows if r[0] in by_id]
        else:
            with_emb = [j for j in by_id.values() if j.embedding is not None]
            if with_emb:
                M = np.vstack([j.embedding for j in with_emb])
                sims = M @ np.asarray(cand_emb, dtype=np.float32)
                order = np.argsort(-sims)[:limit]
                semantic_ids = [with_emb[i].id for i in order]

    # b) skill-overlap retrieval (the "keyword" side of hybrid search)
    cs = set(cand_skills)
    skill_ids = sorted(by_id, key=lambda jid: len(cs & set(by_id[jid].skills or [])), reverse=True)[:limit]
    skill_ids = [jid for jid in skill_ids if cs & set(by_id[jid].skills or [])]

    merged = _rrf(semantic_ids, skill_ids)[:limit]
    return [by_id[jid] for jid in merged]


# ---------------------------------------------------------------- public API
def user_affinity_vector(db: Session, user_id: int):
    """Average embedding of jobs the user saved/applied to (their 'taste')."""
    liked = db.scalars(
        select(Job).join(Interaction, Interaction.job_id == Job.id)
        .where(Interaction.user_id == user_id, Interaction.action.in_(["save", "apply"]))
    ).all()
    embs = [j.embedding for j in liked if j.embedding is not None]
    return np.mean(np.vstack(embs), axis=0) if embs else None


def build_explanation(f: dict, cand_skills: list[str], job: Job, reasons: list[str]) -> dict:
    cs = set(cand_skills)
    return {
        "match_percent": match_percent(f),
        "matched_skills": sorted(cs & set(job.skills or [])),
        "missing_skills": sorted(set(job.skills or []) - cs),
        "experience_ok": bool(f["exp_ok"]),
        "location_ok": f["location_fit"] >= 0.5,
        "reasons": reasons,
    }


def recommend(db: Session, profile: CandidateProfile, top_k: int = 20,
              hide_scams: bool = False) -> list[dict]:
    hidden = {
        i.job_id for i in db.scalars(
            select(Interaction).where(Interaction.user_id == profile.user_id,
                                      Interaction.action == "not_interested"))
    }
    candidates = retrieve_candidates(db, profile.embedding, profile.skills or [], exclude_ids=hidden)
    if hide_scams:
        candidates = [j for j in candidates if j.scam_score < 0.5]
    affinity = user_affinity_vector(db, profile.user_id)
    feats = [
        compute_features(profile.skills or [], profile.years_experience, profile.location,
                         profile.preferred_role, profile.embedding, j, affinity)
        for j in candidates
    ]
    scores, reasons = score_with_reasons(feats)
    results = []
    for job, f, s, r in zip(candidates, feats, scores, reasons):
        # Likely scams get pushed down hard, but are still visible with a warning
        final = s - (2.0 if job.scam_score >= 0.5 else 0.0)
        results.append({"job": job, "rank_score": round(float(final), 4),
                        "explanation": build_explanation(f, profile.skills or [], job, r)})
    results.sort(key=lambda r: r["rank_score"], reverse=True)
    return results[:top_k]


def skill_gap(db: Session, profile: CandidateProfile, strong_threshold: float = 0.7,
              relevant_pool: int = 60, top_n: int = 8) -> dict:
    """
    Which skills would unlock the most jobs?
    1. Take the ~60 jobs most relevant to you (stage-1 retrieval).
    2. A job is a "strong match" if you have >= 70% of its skills and meet the experience.
    3. For each missing skill, count how many NOT-yet-strong jobs would become strong if you learned it.
    """
    pool = [j for j in retrieve_candidates(db, profile.embedding, profile.skills or [], limit=relevant_pool)
            if j.scam_score < 0.5 and j.skills]
    cs = set(profile.skills or [])

    def is_strong(skills: set, job: Job) -> bool:
        js = set(job.skills)
        return len(skills & js) / len(js) >= strong_threshold and profile.years_experience >= job.min_experience

    strong_now = sum(is_strong(cs, j) for j in pool)
    unlocked: dict[str, int] = {}
    demand: dict[str, int] = {}
    for job in pool:
        missing = set(job.skills) - cs
        for s in missing:
            demand[s] = demand.get(s, 0) + 1
            if not is_strong(cs, job) and is_strong(cs | {s}, job):
                unlocked[s] = unlocked.get(s, 0) + 1
    ranked = sorted(demand, key=lambda s: (unlocked.get(s, 0), demand[s]), reverse=True)[:top_n]
    return {
        "current_strong_matches": strong_now,
        "relevant_jobs_considered": len(pool),
        "suggestions": [{"skill": s, "jobs_unlocked": unlocked.get(s, 0), "demand": demand[s]} for s in ranked],
    }


def shortlist(db: Session, job: Job, top_k: int = 20) -> list[dict]:
    """Recruiter view: best candidates for one job, using the same features + model."""
    profiles = db.scalars(select(CandidateProfile).where(CandidateProfile.embedding.is_not(None))).all()
    feats = [compute_features(p.skills or [], p.years_experience, p.location, p.preferred_role,
                              p.embedding, job) for p in profiles]
    scores, reasons = score_with_reasons(feats)
    rows = sorted(zip(profiles, feats, scores, reasons), key=lambda t: t[2], reverse=True)[:top_k]
    return [{
        "candidate_name": p.user.full_name,
        "candidate_email": p.user.email,
        "years_experience": p.years_experience,
        "location": p.location,
        "explanation": build_explanation(f, p.skills or [], job, r),
    } for p, f, _, r in rows]
