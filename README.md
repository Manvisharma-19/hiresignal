# HireSignal

**A job platform for freshers that explains every match, maps your skill gaps, flags fake job postings, and includes a RAG-powered Career Copilot grounded in your own resume.**

🔗 **Live demo:** _add your Vercel link here_ · 📄 **API docs:** _add your Render link here_/docs

<!-- Add a screenshot: save it as docs/screenshot.png and uncomment the next line -->
<!-- ![HireSignal screenshot](docs/screenshot.png) -->

## Why
Job portals show a "match %" with no explanation, freshers are the main targets of fake-job scams, and nobody tells
you *which* skill to learn next. HireSignal fixes all three:

| Feature | How it works |
|---|---|
| **Resume parsing** | PDF → text (pypdf) → skills via spaCy `PhraseMatcher` over a 110-skill taxonomy with aliases; typo-tolerant normalization with RapidFuzz; regex for experience, degree, city |
| **Two-stage recommender** | **Retrieval:** semantic search (bge-small embeddings in **pgvector**) + skill-overlap search, merged with Reciprocal Rank Fusion → ~200 candidates. **Ranking:** **LightGBM LambdaRank** on 10 features (skill coverage, Jaccard, cosine similarity, experience gap, location fit, title fit, recency, popularity, user affinity…) |
| **Explainable matches** | Matched/missing skills + top-3 **SHAP** reasons per job (LightGBM `pred_contrib`). An optional LLM (Groq) only rewrites these facts into friendly text; it never scores |
| **Skill-gap roadmap** | For each missing skill, counts how many relevant jobs would become a *strong match* (≥70% skills) if you learned it |
| **Fake-job detection** | India-specific rules (fees, WhatsApp/Telegram contact, Aadhaar requests, unrealistic pay, personal email) + TF-IDF/Logistic Regression trained on the EMSCAD dataset |
| **Feedback loop** | Views / saves / applies / "not interested" are logged and used to retrain the ranker |
| **Recruiter side** | Post jobs, JD quality score (flags biased wording like "rockstar"/"young"), ranked candidate shortlist |
| **Career Copilot (RAG)** | Chat about your fit, resume and any job. Answers cite your resume `[R]`, the job `[J]` and curated guides `[L]`; made-up citations are stripped |
| **Interview Prep** | JD-specific technical, project and behavioural questions with resume-grounded STAR sample answers, plus scored practice feedback |
| **Skill Learning Copilot** | Week-by-week plans, portfolio projects and official resources for your highest-impact missing skills (curated 88-skill knowledge base), with grounded Q&A |

### How the RAG Copilot works
```
question ──► hybrid retrieval over doc_chunks (pgvector table)
             ├─ your resume, chunked by section (private to you)      → [R1..]
             ├─ the job description, chunked by heading                → [J2..]
             └─ curated learning notes + job-safety/interview guides   → [L1..]
             BM25 + embedding similarity → Reciprocal Rank Fusion → MMR (diversity) → per-source quotas
          + pinned live fact cards: your profile [P1], job facts + LightGBM match analysis [J1]
          ──► Groq LLM (openai/gpt-oss-120b) with strict grounding rules
          ──► citation checker removes any [id] that wasn't retrieved ──► answer + sources
```
- **Design choice:** the LightGBM recommender still owns ranking; RAG only explains, advises and coaches.
- **Works without an API key:** every feature has a deterministic "basic mode" (facts + cited snippets, template questions, heuristic STAR feedback). Set `GROQ_API_KEY` for full AI answers.
- **Safety:** retrieved text is treated as data (prompt-injection rule), resumes are only retrievable by their owner, and per-user rate limiting protects the free LLM quota.

## Architecture
```
React (Vite + Tailwind)  ──►  FastAPI  ──►  PostgreSQL + pgvector
                                 │
                                 ├─ Resume parser   (pypdf, spaCy, RapidFuzz)
                                 ├─ Embeddings      (fastembed: BAAI/bge-small-en-v1.5, ONNX/CPU)
                                 ├─ Recommender     (pgvector + skill search → RRF → LightGBM LambdaRank → SHAP)
                                 ├─ Scam detector   (rules + TF-IDF/LogReg)
                                 └─ Explanations    (template, or Groq LLaMA if a key is set)
```

## Results
_Fill these in from your own runs (`python -m scripts.train_ranker`, `python -m scripts.train_scam`)._

| Model | Metric | Value |
|---|---|---|
| Ranker (LightGBM) | NDCG@10 | … |
| Baseline: semantic similarity only | NDCG@10 | … |
| Baseline: skill overlap only | NDCG@10 | … |
| Scam detector | F1 on the fake class (EMSCAD test split) | … |

> **Note on ranker labels:** before real users exist, the ranker is trained on *synthetic* candidates labelled by a
> noisy rule-based judge (cold start). Those NDCG numbers show the model works, not real-world quality.
> Once 30+ users have 5+ interactions each, `train_ranker` automatically switches to real click/save/apply labels.

## Tech stack
**Backend:** FastAPI, SQLAlchemy, PostgreSQL + pgvector (SQLite for local dev), JWT auth
**ML/NLP:** spaCy, fastembed, LightGBM, scikit-learn, RapidFuzz
**GenAI / RAG:** hybrid BM25 + vector retrieval, RRF, MMR, citation validation, Groq (`openai/gpt-oss-120b`)
**Frontend:** React, Vite, Tailwind CSS, React Router
**DevOps:** Docker, GitHub Actions (tests on SQLite and Postgres), Render, Vercel, Neon

## Run locally
```bash
# backend
cd backend
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload                          # http://localhost:8000/docs
python -m scripts.train_ranker                         # train the ranking model

# frontend (new terminal)
cd frontend
npm install
npm run dev                                            # http://localhost:5173
```
Or run Postgres + the API with Docker: `docker compose up --build`.

Tests: `cd backend && pytest`

A full beginner walkthrough (setup → GitHub → deployment) is in **[GUIDE.md](GUIDE.md)**.

## API overview
| Method | Path | Who |
|---|---|---|
| POST | `/auth/register`, `/auth/login` | everyone |
| POST | `/profile/resume` · GET/PUT `/profile` | candidate |
| GET | `/recommendations` · `/recommendations/skill-gap` · `/recommendations/{id}/explain` | candidate |
| POST | `/recommendations/feedback` | candidate |
| POST | `/copilot/ask` · `/copilot/learn/ask` | candidate |
| GET | `/copilot/interview/{job_id}` · POST `/copilot/interview/{job_id}/feedback` | candidate |
| GET | `/copilot/learning-plan` · `/copilot/status` | candidate / everyone |
| GET | `/jobs` (search) · `/jobs/{id}` | everyone |
| POST | `/jobs` · `/jobs/check` · GET `/jobs/mine` · `/jobs/{id}/shortlist` | recruiter |

## Roadmap
- Retrain the ranker on real interactions; A/B test it against the embedding-only baseline
- RAG evaluation set: retrieval recall and answer faithfulness on 50 labelled questions
- OCR for scanned resumes
- Skill hierarchy (knowing Django implies Python)
- Email alerts for new strong matches

## Data note
Sample jobs use **fictional company names**. Use `scripts/import_jobs_csv.py` to load a real public dataset.
