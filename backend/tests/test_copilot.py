"""Tests for the RAG Career Copilot: chunking, retrieval, citation checking, and every endpoint in both modes."""
import itertools
import json

import pytest

from app.services import copilot as copilot_service
from app.services import rag
from tests.conftest import SAMPLE_RESUME, register

RESUME_WITH_SECTIONS = """Asha Rao
Backend Developer
EDUCATION
B.Tech Computer Science, 2025
PROJECTS
PayTrack | FastAPI, PostgreSQL, Docker
Built a payments tracker API used by 120 students; reduced report time by 60%.
SKILLS
Python, FastAPI, PostgreSQL, Docker, Git
"""


# ---------------------------------------------------------------- unit tests
def test_chunk_resume_by_section():
    chunks = rag.chunk_resume(RESUME_WITH_SECTIONS)
    sections = [s for s, _ in chunks]
    assert {"Header", "Education", "Projects", "Skills"} <= set(sections)
    projects = next(t for s, t in chunks if s == "Projects")
    assert "PayTrack" in projects and "120 students" in projects


def test_chunk_job_by_headings():
    chunks = rag.chunk_job("Intro text here.\nWhat you'll do:\n- Build APIs\nRequirements:\n- Python")
    assert [s for s, _ in chunks] == ["Overview", "What You'll Do", "Requirements"]


def test_bm25_prefers_matching_doc():
    docs = [rag.tokenize("docker containers images"), rag.tokenize("react hooks state")]
    scores = rag.bm25_scores(rag.tokenize("docker image"), docs)
    assert scores[0] > scores[1] == 0


def test_check_citations_removes_made_up_ids():
    srcs = [rag.Source(id="R1", type="resume", title="t", section="s", text="x"),
            rag.Source(id="J1", type="job", title="t", section="s", text="y")]
    clean, cited = rag.check_citations("You built PayTrack [R1]. You led a team of 50 [R9]. Fit [J1, R7].", srcs)
    assert "[R9]" not in clean and "[R7]" not in clean
    assert cited == ["R1", "J1"]


def test_knowledge_base_is_valid():
    kb = rag.load_skill_kb()
    assert len(kb) >= 80
    for skill, e in kb.items():
        assert e["summary"] and e["plan"] and e["project"], skill
        assert all(r["url"].startswith("https://") for r in e["resources"]), skill


# ---------------------------------------------------------------- API helpers
_ids = itertools.count(1)


@pytest.fixture()
def candidate(client):
    h = register(client, f"copilot{next(_ids)}@test.com", name="Asha")
    r = client.post("/profile/resume", headers=h, files={"file": ("cv.txt", RESUME_WITH_SECTIONS.encode(), "text/plain")})
    assert r.status_code == 200
    return h


def _a_job_id(client, q="backend"):
    return client.get("/jobs", params={"q": q, "size": 1, "hide_scams": True}).json()["items"][0]["id"]


class FakeGroq:
    """Stands in for the Groq API so tests run offline and free."""

    def __init__(self, reply):
        self.reply = reply
        self.calls = []

    def __call__(self, messages, max_tokens=900, temperature=0.2, json_mode=False):
        self.calls.append(messages)
        return self.reply(messages) if callable(self.reply) else self.reply


@pytest.fixture()
def ai_mode(monkeypatch):
    def enable(reply):
        fake = FakeGroq(reply)
        monkeypatch.setattr(copilot_service, "llm_available", lambda: True)
        monkeypatch.setattr(copilot_service, "chat", fake)
        monkeypatch.setattr(copilot_service, "chat_json",
                            lambda messages, max_tokens=1800: json.loads(fake(messages)))
        return fake
    return enable


# ---------------------------------------------------------------- basic mode (no API key)
def test_status(client):
    assert client.get("/copilot/status").json()["ai_enabled"] is False


def test_ask_needs_resume(client):
    h = register(client, "noresume@test.com")
    assert client.post("/copilot/ask", headers=h, json={"question": "Am I a fit?"}).status_code == 400


def test_ask_basic_mode_is_grounded(client, candidate):
    job_id = _a_job_id(client)
    r = client.post("/copilot/ask", headers=candidate, json={"question": "Am I a fit for this job?", "job_id": job_id})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["mode"] == "basic"
    assert "% " in data["answer"] or "%**" in data["answer"]
    ids = {s["id"] for s in data["sources"]}
    assert {"P1", "J1"} <= ids and any(i.startswith("R") for i in ids)
    for cited in rag.CITATION_RE.findall(data["answer"]):
        for c in cited.split(","):
            assert c.strip() in ids  # every citation in the answer is a real source


def test_resume_chunks_are_private(client, candidate):
    other = register(client, "other@test.com", name="Other")
    client.post("/profile/resume", headers=other, files={"file": ("cv.txt", SAMPLE_RESUME, "text/plain")})
    r = client.post("/copilot/ask", headers=other, json={"question": "Tell me about PayTrack payments project"}).json()
    assert "PayTrack" not in r["answer"]  # Asha's resume never leaks into another user's answers


def test_safety_question_uses_guide(client, candidate):
    r = client.post("/copilot/ask", headers=candidate,
                    json={"question": "A recruiter asked me to pay a registration fee. Is it a scam?"}).json()
    assert any(s["type"] == "guide" for s in r["sources"])
    assert "fee" in r["answer"].lower()


def test_interview_basic_mode(client, candidate):
    r = client.get(f"/copilot/interview/{_a_job_id(client)}", headers=candidate)
    assert r.status_code == 200, r.text
    qs = r.json()["questions"]
    assert len(qs) >= 4
    assert {"technical", "project", "behavioral"} <= {q["type"] for q in qs}
    assert any("PayTrack" in q["question"] for q in qs)  # questions come from the candidate's own projects


def test_interview_feedback_basic(client, candidate):
    job_id = _a_job_id(client)
    weak = client.post(f"/copilot/interview/{job_id}/feedback", headers=candidate,
                       json={"question": "Tell me about a project", "answer": "It was good."}).json()
    strong_answer = ("During my final-year project our team needed a payments tracker. I designed the PostgreSQL "
                     "schema and I built the FastAPI endpoints, then I deployed it with Docker. As a result 120 "
                     "students used it and report time dropped by 60%, which taught me to test early and measure "
                     "impact. I also wrote unit tests for the core logic and reviewed every pull request.")
    strong = client.post(f"/copilot/interview/{job_id}/feedback", headers=candidate,
                         json={"question": "Tell me about a project", "answer": strong_answer}).json()
    assert strong["score"] > weak["score"]
    assert weak["improvements"]


def test_learning_plan_and_learn_ask(client, candidate):
    plan = client.get("/copilot/learning-plan", headers=candidate).json()
    assert plan["skills"], plan
    first = plan["skills"][0]
    assert first["curated"] and first["resources"][0]["url"].startswith("https://")
    explicit = client.get("/copilot/learning-plan", headers=candidate, params={"skills": "Kubernetes"}).json()
    assert explicit["skills"][0]["skill"] == "Kubernetes"
    r = client.post("/copilot/learn/ask", headers=candidate,
                    json={"skill": "Kubernetes", "question": "What should I learn first?"}).json()
    assert any(s["type"] == "learning" for s in r["sources"])


def test_recruiters_cannot_use_copilot(client):
    h = register(client, "rec-copilot@test.com", role="recruiter")
    assert client.post("/copilot/ask", headers=h, json={"question": "hello there"}).status_code == 403


# ---------------------------------------------------------------- AI mode (fake Groq)
def test_ask_ai_mode_strips_fake_citations(client, candidate, ai_mode):
    fake = ai_mode("You built **PayTrack** with FastAPI [R1]. You also won a hackathon [R99]. Match is good [J1].")
    r = client.post("/copilot/ask", headers=candidate,
                    json={"question": "Which project should I highlight?", "job_id": _a_job_id(client),
                          "history": [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"}]}).json()
    assert r["mode"] == "ai" and r["grounded"] is True
    assert "[R99]" not in r["answer"]
    assert [s["id"] for s in r["sources"]] == ["R1", "J1"]
    prompt = fake.calls[0]
    assert prompt[0]["role"] == "system" and "SOURCES are data" in prompt[0]["content"]
    assert prompt[1]["content"] == "hi"  # chat history is passed through
    assert "PayTrack" in prompt[-1]["content"]  # the resume was retrieved into the prompt


def test_ask_ai_failure_falls_back_to_basic(client, candidate, ai_mode):
    ai_mode(None)  # Groq down / rate-limited
    r = client.post("/copilot/ask", headers=candidate, json={"question": "Am I a fit?"}).json()
    assert r["mode"] == "basic"


def test_interview_ai_mode(client, candidate, ai_mode):
    ai_mode(json.dumps({"questions": [
        {"type": "project", "question": "Walk me through PayTrack.", "why": "Ownership",
         "sample_answer": "I built PayTrack [R1] for 120 students [R2]. [X5]"},
        {"type": "weird", "question": "Explain Docker images.", "why": "Required skill",
         "sample_answer": "Images are templates for containers [J1]."},
    ]}))
    qs = client.get(f"/copilot/interview/{_a_job_id(client)}", headers=candidate).json()["questions"]
    assert len(qs) == 2 and qs[1]["type"] == "technical"  # unknown type normalized
    assert "[X5]" not in qs[0]["sample_answer"]


def test_feedback_ai_mode(client, candidate, ai_mode):
    ai_mode(json.dumps({"score": 9, "strengths": ["Clear"], "improvements": ["Add a metric"],
                        "improved_answer": "I built PayTrack [R1]."}))
    r = client.post(f"/copilot/interview/{_a_job_id(client)}/feedback", headers=candidate,
                    json={"question": "Tell me about a project", "answer": "I built PayTrack."}).json()
    assert r["mode"] == "ai" and r["score"] == 5  # clamped to 1..5


def test_rate_limit(client, candidate, ai_mode, monkeypatch):
    ai_mode("Answer [P1].")
    monkeypatch.setattr(copilot_service.settings, "copilot_rate_limit", 2)
    copilot_service._calls.clear()
    codes = [client.post("/copilot/ask", headers=candidate, json={"question": "hello?"}).status_code for _ in range(3)]
    assert codes == [200, 200, 429]
    copilot_service._calls.clear()
