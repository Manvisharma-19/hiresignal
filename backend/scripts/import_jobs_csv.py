"""
Import REAL job postings from a CSV file (e.g. Kaggle "LinkedIn Job Postings 2023-2024").

Usage:
    python -m scripts.import_jobs_csv data/postings.csv --limit 3000

The CSV needs at least: title, description. Optional: company_name/company, location,
skills, remote_allowed, min_salary, max_salary.
Skills are extracted from the description automatically.
"""
import argparse
import csv
import sys

from app.database import SessionLocal, init_db
from app.models import Job
from app.services.embeddings import embed_texts, job_text
from app.services.indexing import prepare_job

csv.field_size_limit(sys.maxsize if sys.maxsize < 2**31 else 2**31 - 1)


def _get(row: dict, *keys, default=""):
    for k in keys:
        if row.get(k):
            return row[k]
    return default


def _float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def main():
    p = argparse.ArgumentParser()
    p.add_argument("csv_path")
    p.add_argument("--limit", type=int, default=2000)
    p.add_argument("--usd-to-lpa", type=float, default=0.0,
                   help="If salaries are yearly USD, multiply by this to get LPA (e.g. 0.00085). 0 = skip salaries.")
    args = p.parse_args()

    init_db()
    jobs = []
    with open(args.csv_path, newline="", encoding="utf-8", errors="ignore") as f:
        for row in csv.DictReader(f):
            title, desc = _get(row, "title"), _get(row, "description")
            if not title or len(desc) < 50:
                continue
            smin, smax = _float(_get(row, "min_salary")), _float(_get(row, "max_salary"))
            if args.usd_to_lpa:
                smin = round(smin * args.usd_to_lpa, 1) if smin else None
                smax = round(smax * args.usd_to_lpa, 1) if smax else None
            else:
                smin = smax = None
            skills_raw = _get(row, "skills", "skills_desc")
            jobs.append(prepare_job(Job(
                title=title[:250], company=_get(row, "company_name", "company", default="Unknown")[:250],
                location=_get(row, "location")[:100], remote=_get(row, "remote_allowed") in ("1", "1.0", "True", "true"),
                description=desc[:8000], skills=[s for s in skills_raw.split(",") if s.strip()][:20],
                salary_min=smin, salary_max=smax,
            ), embed=False))
            if len(jobs) >= args.limit:
                break

    print(f"Embedding {len(jobs)} jobs (this can take a few minutes)...")
    for i in range(0, len(jobs), 64):
        chunk = jobs[i:i + 64]
        for j, v in zip(chunk, embed_texts([job_text(j.title, j.skills, j.description) for j in chunk])):
            j.embedding = v
    with SessionLocal() as db:
        db.add_all(jobs)
        db.commit()
    print(f"Imported {len(jobs)} jobs.")


if __name__ == "__main__":
    main()
