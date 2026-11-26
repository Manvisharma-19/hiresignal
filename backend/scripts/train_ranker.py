"""
Train the LightGBM LambdaRank model (stage 2 of the recommender).

    python -m scripts.train_ranker                 # auto: real interactions if enough, else synthetic
    python -m scripts.train_ranker --source synthetic

WHERE DO LABELS COME FROM?
- interactions (best): real users' clicks. apply=3, save=2, view=1, not_interested=0.
- synthetic (cold start): before you have users, we simulate candidates and label each
  (candidate, job) pair with a noisy "recruiter judgement" formula. This teaches the model
  sensible behaviour on day one; retrain on real interactions once you have them.

It prints NDCG@10 for the trained model vs two simple baselines, so you can put
honest numbers on your resume (say which label source you used!).
"""
import argparse
import warnings
import json
import random
from collections import defaultdict
from pathlib import Path

import lightgbm as lgb
import numpy as np
from sklearn.metrics import ndcg_score
from sqlalchemy import select

from app.database import SessionLocal, init_db
from app.models import CandidateProfile, Interaction, Job
from app.services.embeddings import backend_name, embed_texts, profile_text
from app.services.recommender import FEATURES, RANKER_META_PATH, RANKER_PATH, compute_features
from scripts.seed import CITIES, ROLES

warnings.filterwarnings("ignore", category=Warning, module="lightgbm")
ACTION_LABEL = {"apply": 3, "save": 2, "view": 1, "not_interested": 0}


# ------------------------------------------------------------------ synthetic data
def synthetic_dataset(jobs: list[Job], n_candidates: int, rng: random.Random):
    all_skills = sorted({s for core, opt, _ in ROLES.values() for s in core + opt})
    cands = []
    for _ in range(n_candidates):
        role = rng.choice(list(ROLES))
        core, opt, _ = ROLES[role]
        skills = set(rng.sample(core, k=rng.randint(max(1, len(core) // 2), len(core))))
        skills |= set(rng.sample(opt, k=rng.randint(0, min(3, len(opt)))))
        skills |= set(rng.sample(all_skills, k=rng.randint(0, 3)))  # some unrelated skills (noise)
        years = rng.choice([0, 0, 0, 0.5, 1, 2, 3, 5])
        pref = role if rng.random() < 0.8 else rng.choice(list(ROLES))
        cands.append(dict(role=role, skills=sorted(skills), years=float(years),
                          location=rng.choice(CITIES + [""]), pref=pref))
    embs = embed_texts([profile_text(c["pref"], c["skills"], "") for c in cands])

    job_embs = {j.id: j.embedding for j in jobs}
    role_jobs = defaultdict(list)
    for j in jobs:
        for role in ROLES:
            if role.lower() in j.title.lower():
                role_jobs[role].append(j.id)

    X, y, groups = [], [], []
    for c, emb in zip(cands, embs):
        # 50% of candidates "already saved" 2 jobs of their role -> taste vector
        affinity = None
        if role_jobs[c["role"]] and rng.random() < 0.5:
            liked = rng.sample(role_jobs[c["role"]], k=min(2, len(role_jobs[c["role"]])))
            affinity = np.mean([job_embs[i] for i in liked], axis=0)
        rows, labels = [], []
        for job in jobs:
            f = compute_features(c["skills"], c["years"], c["location"], c["pref"], emb, job, affinity)
            labels.append(_judge(f, job, rng))
            rows.append([f[k] for k in FEATURES])
        X.extend(rows)
        y.extend(labels)
        groups.append(len(rows))
    return np.array(X), np.array(y), groups


def _judge(f: dict, job: Job, rng: random.Random) -> int:
    """A noisy recruiter: skills matter most, then fit of role, experience and location."""
    if job.scam_score >= 0.5:
        return 0
    sem = max(0.0, min(1.0, (f["semantic_sim"] - 0.2) / 0.6))
    u = (0.45 * f["skill_coverage"] + 0.15 * sem + 0.15 * f["exp_ok"] + 0.08 * f["location_fit"]
         + 0.12 * f["title_fit"] + 0.05 * f["user_affinity"] + rng.gauss(0, 0.05))
    if f["exp_gap"] < -2:
        u -= 0.15
    return 3 if u > 0.72 else 2 if u > 0.58 else 1 if u > 0.45 else 0


# ------------------------------------------------------------------ real interactions
def interactions_dataset(db):
    by_user = defaultdict(dict)
    for it in db.scalars(select(Interaction)).all():
        prev = by_user[it.user_id].get(it.job_id, -1)
        by_user[it.user_id][it.job_id] = max(prev, ACTION_LABEL[it.action]) if it.action != "not_interested" else 0
    X, y, groups = [], [], []
    for user_id, labels in by_user.items():
        profile = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user_id))
        if profile is None or profile.embedding is None or len(labels) < 5:
            continue
        rows = []
        for job_id, label in labels.items():
            job = db.get(Job, job_id)
            if job is None:
                continue
            f = compute_features(profile.skills or [], profile.years_experience, profile.location,
                                 profile.preferred_role, profile.embedding, job)
            rows.append([f[k] for k in FEATURES])
            y.append(label)
        X.extend(rows)
        groups.append(len(rows))
    return np.array(X), np.array(y), groups


# ------------------------------------------------------------------ evaluation
def mean_ndcg(y, scores, groups, k=10):
    out, i = [], 0
    for g in groups:
        yt, ys = y[i:i + g], scores[i:i + g]
        i += g
        if yt.max() > 0 and g > 1:
            out.append(ndcg_score([yt], [ys], k=k))
    return float(np.mean(out)) if out else 0.0


def split_groups(X, y, groups, test_frac, rng):
    idx, start = [], 0
    for g in groups:
        idx.append((start, g))
        start += g
    rng.shuffle(idx)
    n_test = max(1, int(len(idx) * test_frac))
    parts = []
    for chunk in (idx[n_test:], idx[:n_test]):
        rows = np.concatenate([np.arange(s, s + g) for s, g in chunk])
        parts.append((X[rows], y[rows], [g for _, g in chunk]))
    return parts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=["auto", "synthetic", "interactions"], default="auto")
    ap.add_argument("--candidates", type=int, default=400, help="synthetic candidates to simulate")
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    rng = random.Random(args.seed)
    init_db()

    with SessionLocal() as db:
        jobs = db.scalars(select(Job).where(Job.is_active.is_(True), Job.embedding.is_not(None))).all()
        if not jobs:
            raise SystemExit("No jobs in the database. Run: python -m scripts.seed")
        source = args.source
        if source in ("auto", "interactions"):
            X, y, groups = interactions_dataset(db)
            if len(groups) >= 30:
                source = "interactions"
            elif source == "interactions":
                raise SystemExit(f"Only {len(groups)} users with 5+ interactions; need 30. Use --source synthetic.")
            else:
                source = "synthetic"
        if source == "synthetic":
            print(f"Simulating {args.candidates} candidates x {len(jobs)} jobs ...")
            X, y, groups = synthetic_dataset(jobs, args.candidates, rng)

    (Xtr, ytr, gtr), (Xte, yte, gte) = split_groups(X, y, groups, 0.2, rng)
    model = lgb.LGBMRanker(objective="lambdarank", n_estimators=300, learning_rate=0.05,
                           num_leaves=31, min_child_samples=20, subsample=0.8, subsample_freq=1,
                           colsample_bytree=0.9, random_state=args.seed, verbose=-1)
    model.fit(Xtr, ytr, group=gtr, eval_set=[(Xte, yte)], eval_group=[gte], eval_at=[10],
              callbacks=[lgb.early_stopping(30, verbose=False)])

    col = {name: i for i, name in enumerate(FEATURES)}
    metrics = {
        "label_source": source,
        "embedding_backend": backend_name(),
        "train_queries": len(gtr),
        "test_queries": len(gte),
        "ndcg@10_lightgbm": round(mean_ndcg(yte, model.predict(Xte), gte), 4),
        "ndcg@10_semantic_only": round(mean_ndcg(yte, Xte[:, col["semantic_sim"]], gte), 4),
        "ndcg@10_skill_overlap_only": round(mean_ndcg(yte, Xte[:, col["skill_coverage"]], gte), 4),
    }
    RANKER_PATH.parent.mkdir(exist_ok=True)
    model.booster_.save_model(str(RANKER_PATH))
    RANKER_META_PATH.write_text(json.dumps(metrics, indent=2))
    importance = sorted(zip(FEATURES, model.booster_.feature_importance("gain")), key=lambda t: -t[1])

    print("\n=== Ranker trained ===")
    for k, v in metrics.items():
        print(f"{k:30s} {v}")
    print("\nFeature importance (gain):")
    for name, gain in importance:
        print(f"  {name:16s} {gain:10.1f}")
    print(f"\nSaved {RANKER_PATH.relative_to(Path.cwd()) if RANKER_PATH.is_relative_to(Path.cwd()) else RANKER_PATH}")


if __name__ == "__main__":
    main()
