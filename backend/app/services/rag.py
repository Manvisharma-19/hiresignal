"""
RAG core: chunking -> hybrid retrieval -> numbered sources for the LLM -> citation checking.

Knowledge sources (all stored in the doc_chunks table with embeddings):
  resume   : the candidate's own resume, split by section (Projects, Experience...)  -> cited as [R1], [R2]...
  job      : a job description, split by section                                   -> cited as [J2], [J3]...
  learning : curated notes for 88 skills (data/knowledge/skills.json)               -> cited as [L1], [L2]...
  guide    : job-safety and interview guides (data/knowledge/job_safety.md)         -> cited as [L..] too
Plus two "pinned" fact cards computed live (never stale):
  [P1] the candidate's profile facts, [J1] the job's facts + match analysis.

Retrieval = BM25 keyword search + embedding similarity, fused with Reciprocal Rank Fusion,
then MMR (maximal marginal relevance) so we don't send five near-identical chunks.
"""
import hashlib
import json
import math
import re
import string
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..models import AppMeta, CandidateProfile, DocChunk, Job
from .embeddings import backend_name, cosine, embed_text, embed_texts

KNOWLEDGE_DIR = Path(__file__).resolve().parents[2] / "data" / "knowledge"
MAX_CHUNK_CHARS = 700

RESUME_HEADINGS = [
    "summary", "profile", "objective", "about me", "education", "academic", "experience",
    "work experience", "professional experience", "internship", "internships", "projects",
    "personal projects", "academic projects", "skills", "technical skills", "core skills",
    "certifications", "certificates", "achievements", "awards", "publications", "leadership",
    "positions of responsibility", "extracurricular", "extra-curricular", "activities",
    "open source", "volunteering", "languages", "hobbies", "coursework", "relevant coursework",
]

STOPWORDS = set("""a an and are as at be by for from has have i in is it its me my of on or our so
that the this to was we were what when where which who why will with you your do does did can how
am about into than then them they their there these those just also very""".split())


# ------------------------------------------------------------------ text helpers
def tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9][a-z0-9+#.]*", text.lower()) if t not in STOPWORDS and len(t) > 1]


def _is_heading(line: str) -> str | None:
    clean = re.sub(r"[^a-zA-Z &/-]", "", line).strip().lower()
    if not clean or len(clean) > 40:
        return None
    for h in RESUME_HEADINGS:
        if clean == h or clean.startswith(h + " ") and len(clean) <= len(h) + 12:
            return string.capwords(h)
    if line.strip().isupper() and 3 <= len(clean) <= 30 and len(clean.split()) <= 4:
        return string.capwords(clean)
    return None


def _pack(lines: list[str], max_chars: int = MAX_CHUNK_CHARS) -> list[str]:
    """Group lines into chunks of up to max_chars, never splitting a line."""
    chunks, cur = [], ""
    for line in lines:
        line = line.strip()
        if not line:
            continue
        if cur and len(cur) + len(line) + 1 > max_chars:
            chunks.append(cur)
            cur = line
        else:
            cur = f"{cur}\n{line}" if cur else line
    if cur:
        chunks.append(cur)
    return chunks


def chunk_resume(text: str) -> list[tuple[str, str]]:
    """Returns [(section, chunk_text)]. Text before the first heading becomes 'Header'."""
    sections: list[tuple[str, list[str]]] = [("Header", [])]
    for line in text.splitlines():
        heading = _is_heading(line)
        if heading:
            sections.append((heading, []))
        else:
            sections[-1][1].append(line)
    out = []
    for name, lines in sections:
        for piece in _pack(lines):
            if len(piece) >= 20:
                out.append((name, piece))
    if not out and text.strip():  # resume with no recognizable headings
        out = [("Resume", p) for p in _pack(text.splitlines())]
    return out


def chunk_job(description: str) -> list[tuple[str, str]]:
    """Split a job description on lines that look like headings ('Requirements:', 'What you'll do:')."""
    sections: list[tuple[str, list[str]]] = [("Overview", [])]
    for line in description.splitlines():
        s = line.strip()
        if s.endswith(":") and len(s) <= 50:
            sections.append((string.capwords(s[:-1].strip()), []))
        else:
            sections[-1][1].append(line)
    out = [(name, piece) for name, lines in sections for piece in _pack(lines)]
    return out or [("Overview", description[:MAX_CHUNK_CHARS])]


# ------------------------------------------------------------------ indexing
def _add_chunks(db: Session, rows: list[dict]) -> None:
    if not rows:
        return
    vectors = embed_texts([f"{r['title']} - {r['section']}\n{r['text']}" for r in rows])
    for r, v in zip(rows, vectors):
        db.add(DocChunk(**r, embedding=v))


def index_resume(db: Session, profile: CandidateProfile) -> int:
    db.execute(delete(DocChunk).where(DocChunk.source_type == "resume",
                                      DocChunk.owner_user_id == profile.user_id))
    rows = [dict(owner_user_id=profile.user_id, source_type="resume", source_id=str(profile.id),
                 title="Your resume", section=section, text=text)
            for section, text in chunk_resume(profile.resume_text or "")]
    _add_chunks(db, rows)
    db.commit()
    return len(rows)


def index_job(db: Session, job: Job) -> int:
    db.execute(delete(DocChunk).where(DocChunk.source_type == "job", DocChunk.source_id == str(job.id)))
    rows = [dict(source_type="job", source_id=str(job.id), title=f"{job.title} at {job.company}",
                 section=section, text=text) for section, text in chunk_job(job.description)]
    _add_chunks(db, rows)
    db.commit()
    return len(rows)


def _ensure_resume(db: Session, profile: CandidateProfile) -> None:
    exists = db.scalar(select(DocChunk.id).where(DocChunk.source_type == "resume",
                                                 DocChunk.owner_user_id == profile.user_id).limit(1))
    if not exists and profile.resume_text:
        index_resume(db, profile)


def _ensure_job(db: Session, job: Job) -> None:
    exists = db.scalar(select(DocChunk.id).where(DocChunk.source_type == "job",
                                                 DocChunk.source_id == str(job.id)).limit(1))
    if not exists:
        index_job(db, job)


def load_skill_kb() -> dict:
    return json.loads((KNOWLEDGE_DIR / "skills.json").read_text(encoding="utf-8"))


def _knowledge_rows() -> list[dict]:
    rows = []
    for skill, e in load_skill_kb().items():
        url = e["resources"][0]["url"] if e.get("resources") else ""
        rows.append(dict(source_type="learning", source_id=skill, title=f"{skill} learning notes",
                         section="Overview", url=url,
                         text=f"{e['summary']} Why employers want it: {e['why']} "
                              f"Key concepts: {', '.join(e['concepts'])}."))
        rows.append(dict(source_type="learning", source_id=skill, title=f"{skill} learning notes",
                         section="Study plan and project", url=url,
                         text="Study plan: " + " | ".join(e["plan"]) + f". Portfolio project idea: {e['project']}"))
        rows.append(dict(source_type="learning", source_id=skill, title=f"{skill} learning notes",
                         section="Resources", url=url,
                         text="Recommended free resources: " + "; ".join(
                             f"{r['title']} ({r['url']})" for r in e["resources"])))
    guide = (KNOWLEDGE_DIR / "job_safety.md").read_text(encoding="utf-8")
    doc_title = "Guide"
    for block in re.split(r"\n(?=#{1,2} )", guide):
        lines = block.strip().splitlines()
        if not lines:
            continue
        if lines[0].startswith("# "):
            doc_title = lines[0][2:].strip().capitalize()
            lines = lines[1:]
            if not lines:
                continue
        if lines[0].startswith("## "):
            section, body = lines[0][3:].strip(), " ".join(lines[1:]).strip()
            if body:
                rows.append(dict(source_type="guide", source_id=doc_title.lower().replace(" ", "_"),
                                 title=doc_title, section=section, text=body))
    return rows


def ensure_knowledge_index(db: Session) -> int:
    """(Re)index the curated knowledge base when its files or the embedding backend change."""
    files = sorted(KNOWLEDGE_DIR.glob("*"))
    digest = hashlib.sha256(b"".join(f.read_bytes() for f in files) + backend_name().encode()).hexdigest()[:16]
    meta = db.get(AppMeta, "knowledge_version")
    if meta and meta.value == digest:
        return 0
    db.execute(delete(DocChunk).where(DocChunk.source_type.in_(["learning", "guide"])))
    rows = _knowledge_rows()
    for i in range(0, len(rows), 64):
        _add_chunks(db, rows[i:i + 64])
    if meta:
        meta.value = digest
    else:
        db.add(AppMeta(key="knowledge_version", value=digest))
    db.commit()
    return len(rows)


# ------------------------------------------------------------------ retrieval
@dataclass
class Source:
    id: str  # citation label, e.g. "R2"
    type: str  # resume | job | learning | guide | profile
    title: str
    section: str
    text: str
    url: str = ""
    score: float = 0.0
    embedding: object = field(default=None, repr=False)

    def public(self, snippet_chars: int = 320) -> dict:
        t = self.text if len(self.text) <= snippet_chars else self.text[:snippet_chars].rsplit(" ", 1)[0] + "…"
        return {"id": self.id, "type": self.type, "title": self.title, "section": self.section,
                "snippet": t, "url": self.url}


def bm25_scores(query_tokens: list[str], docs_tokens: list[list[str]], k1: float = 1.5, b: float = 0.75) -> list[float]:
    n = len(docs_tokens)
    if not n or not query_tokens:
        return [0.0] * n
    avgdl = sum(len(d) for d in docs_tokens) / n or 1.0
    df = Counter(t for d in docs_tokens for t in set(d))
    scores = []
    for d in docs_tokens:
        tf = Counter(d)
        s = 0.0
        for q in set(query_tokens):
            if q not in tf:
                continue
            idf = math.log(1 + (n - df[q] + 0.5) / (df[q] + 0.5))
            s += idf * tf[q] * (k1 + 1) / (tf[q] + k1 * (1 - b + b * len(d) / avgdl))
        scores.append(s)
    return scores


def hybrid_rank(query: str, chunks: list[DocChunk], query_emb=None) -> list[tuple[DocChunk, float]]:
    """BM25 + vector similarity fused with Reciprocal Rank Fusion. Returns [(chunk, fused_score)] best first."""
    if not chunks:
        return []
    q_emb = embed_text(query) if query_emb is None else query_emb
    dense = [cosine(q_emb, c.embedding) for c in chunks]
    sparse = bm25_scores(tokenize(query), [tokenize(f"{c.title} {c.section} {c.text}") for c in chunks])
    fused = [0.0] * len(chunks)
    for scores in (dense, sparse):
        for rank, i in enumerate(sorted(range(len(chunks)), key=lambda i: scores[i], reverse=True)):
            fused[i] += 1.0 / (60 + rank + 1)
    order = sorted(range(len(chunks)), key=lambda i: fused[i], reverse=True)
    return [(chunks[i], fused[i]) for i in order]


def mmr_select(ranked: list[tuple[DocChunk, float]], k: int, lam: float = 0.7) -> list[tuple[DocChunk, float]]:
    """Maximal Marginal Relevance: prefer relevant chunks that aren't near-duplicates of ones already picked."""
    if len(ranked) <= k:
        return ranked
    top = ranked[0][1] or 1.0
    picked, rest = [ranked[0]], ranked[1:]
    while rest and len(picked) < k:
        def mmr(item):
            redundancy = max(cosine(item[0].embedding, p[0].embedding) for p in picked)
            return lam * (item[1] / top) - (1 - lam) * redundancy
        best = max(rest, key=mmr)
        picked.append(best)
        rest.remove(best)
    return picked


def retrieve(db: Session, query: str, *, user_id: int | None = None, job: Job | None = None,
             include_resume: bool = True, include_learning: bool = False, include_guides: bool = False,
             learning_skills: list[str] | None = None, k_resume: int = 4, k_job: int = 3,
             k_learning: int = 4) -> list[DocChunk]:
    """Pick the best chunks per source type (so the resume never crowds out the job, and vice versa)."""
    q_emb = embed_text(query)
    picked: list[DocChunk] = []

    def take(stmt, k):
        chunks = db.scalars(stmt).all()
        picked.extend(c for c, _ in mmr_select(hybrid_rank(query, chunks, q_emb), k))

    if include_resume and user_id is not None:
        take(select(DocChunk).where(DocChunk.source_type == "resume", DocChunk.owner_user_id == user_id), k_resume)
    if job is not None:
        take(select(DocChunk).where(DocChunk.source_type == "job", DocChunk.source_id == str(job.id)), k_job)
    if include_learning or include_guides:
        types = (["learning"] if include_learning else []) + (["guide"] if include_guides else [])
        stmt = select(DocChunk).where(DocChunk.source_type.in_(types))
        if learning_skills:
            stmt = stmt.where((DocChunk.source_type == "guide") | DocChunk.source_id.in_(learning_skills))
        take(stmt, k_learning)
    return picked


def prepare_sources(db: Session, profile: CandidateProfile | None, job: Job | None) -> None:
    """Make sure the resume and job are chunked + embedded (older data is indexed on first use)."""
    if profile is not None:
        _ensure_resume(db, profile)
    if job is not None:
        _ensure_job(db, job)


def label_sources(chunks: list[DocChunk], pinned: list[Source] | None = None) -> list[Source]:
    """Give every source a short citation id: R = resume, J = job, L = learning/guide, P = profile."""
    out = list(pinned or [])
    counters = Counter(s.id[0] for s in out)
    prefix = {"resume": "R", "job": "J", "learning": "L", "guide": "L"}
    for c in chunks:
        p = prefix[c.source_type]
        counters[p] += 1
        out.append(Source(id=f"{p}{counters[p]}", type=c.source_type, title=c.title, section=c.section,
                          text=c.text, url=c.url, embedding=c.embedding))
    return out


def profile_card(profile: CandidateProfile) -> Source:
    text = (f"Candidate profile. Preferred role: {profile.preferred_role or 'not set'}. "
            f"Years of experience: {profile.years_experience:g}. Education: {profile.education or 'not set'}. "
            f"Location: {profile.location or 'not set'}. Skills: {', '.join(profile.skills or []) or 'none listed'}.")
    return Source(id="P1", type="profile", title="Your HireSignal profile", section="Facts", text=text)


def job_card(job: Job, exp: dict | None) -> Source:
    salary = (f"{job.salary_min or job.salary_max}-{job.salary_max or job.salary_min} LPA"
              if (job.salary_min or job.salary_max) else "not disclosed")
    text = (f"Job facts. Title: {job.title}. Company: {job.company}. Location: "
            f"{'Remote' if job.remote else job.location or 'not given'}. Type: {job.job_type}. "
            f"Minimum experience: {job.min_experience:g} years. Salary: {salary}. "
            f"Required skills: {', '.join(job.skills or [])}.")
    if exp:
        text += (f" HireSignal match analysis: {exp['match_percent']}% match. "
                 f"Candidate already has: {', '.join(exp['matched_skills']) or 'none of the listed skills'}. "
                 f"Missing: {', '.join(exp['missing_skills']) or 'nothing'}. "
                 f"Meets experience requirement: {'yes' if exp['experience_ok'] else 'no'}.")
    if job.scam_score >= 0.3:
        text += f" Fraud-risk score: {job.scam_score:.0%}. Warning signs: {'; '.join(job.scam_reasons)}."
    return Source(id="J1", type="job", title=f"{job.title} at {job.company}", section="Facts", text=text)


def format_sources(sources: list[Source]) -> str:
    return "\n\n".join(f"[{s.id}] ({s.title} · {s.section})\n{s.text}" for s in sources)


CITATION_RE = re.compile(r"\[([A-Z]\d{1,2}(?:\s*,\s*[A-Z]\d{1,2})*)\]")


def check_citations(answer: str, sources: list[Source]) -> tuple[str, list[str]]:
    """Keep only citations that point to real sources; remove made-up ones. Returns (clean_answer, cited_ids)."""
    valid = {s.id for s in sources}
    cited: list[str] = []

    def fix(m):
        ids = [x.strip() for x in m.group(1).split(",")]
        good = [i for i in ids if i in valid]
        for i in good:
            if i not in cited:
                cited.append(i)
        return "".join(f"[{i}]" for i in good)

    clean = CITATION_RE.sub(fix, answer)
    clean = re.sub(r"[ \t]+([.,;:])", r"\1", clean)
    return clean.strip(), cited


def chunk_vectors_backend_ok(db: Session) -> bool:
    """Used by tests: every stored chunk has an embedding of the right size."""
    dims = {len(np.asarray(c.embedding)) for c in db.scalars(select(DocChunk)).all() if c.embedding is not None}
    return dims <= {384}
