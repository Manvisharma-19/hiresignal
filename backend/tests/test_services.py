"""Unit tests for the NLP / ML building blocks (no API involved)."""
from datetime import datetime, timezone

from app.models import Job
from app.services.embeddings import cosine, embed_texts
from app.services.jd_quality import jd_quality
from app.services.recommender import FEATURES, compute_features, match_percent
from app.services.resume_parser import extract_education, extract_location, extract_years_experience, parse_resume
from app.services.scam_detector import scam_check
from app.services.skills import extract_skills, normalize_skill, normalize_skills
from tests.conftest import SAMPLE_RESUME


# ---------- skills ----------
def test_extract_skills_handles_aliases():
    text = "Worked with ReactJS, node.js, Postgres, sklearn and k8s. Comfortable with CI/CD and AI/ML."
    skills = extract_skills(text)
    for s in ["React", "Node.js", "PostgreSQL", "Scikit-learn", "Kubernetes", "CI/CD", "Machine Learning"]:
        assert s in skills, s


def test_ordinary_words_are_not_skills():
    skills = extract_skills("I like to go to the gym and rest. Good communication with the team.")
    assert "Go" not in skills and "REST APIs" not in skills and "Communication" not in skills


def test_normalize_skill_fixes_typos():
    assert normalize_skill("kubernates") == "Kubernetes"
    assert normalize_skill("ReactJS") == "React"
    assert normalize_skill("totally-unknown-thing") is None
    assert normalize_skills(["python", "Python3", "Underwater Basket Weaving"]) == ["Python", "Underwater Basket Weaving"]


# ---------- resume parsing ----------
def test_parse_resume_txt():
    p = parse_resume(SAMPLE_RESUME, "resume.txt")
    assert {"Python", "FastAPI", "PostgreSQL", "Docker"} <= set(p["skills"])
    assert p["years_experience"] == 1.0
    assert p["education"] == "B.Tech"
    assert p["location"] == "Bengaluru"
    assert p["preferred_role"] == "Backend Developer"


def test_small_extractors():
    assert extract_years_experience("Over 3+ years of professional experience") == 3.0
    assert extract_years_experience("Fresher, no experience yet") == 0.0
    assert extract_education("MCA from XYZ University") == "MCA"
    assert extract_location("Lives in Bangalore") == "Bengaluru"


# ---------- embeddings ----------
def test_embeddings_are_normalized_and_meaningful():
    a, b, c = embed_texts(["python backend developer fastapi", "backend developer python apis", "graphic design figma"])
    assert abs(float((a * a).sum()) - 1.0) < 1e-4
    assert cosine(a, b) > cosine(a, c)


# ---------- scam detection ----------
def test_scam_rules_flag_fee_requests():
    score, reasons = scam_check("Data entry job", "Quick Jobs", "Pay registration fee of Rs 999. Contact on WhatsApp. "
                                "No interview, direct joining.", contact_email="hr.quick@gmail.com")
    assert score >= 0.5
    assert any("fee" in r.lower() for r in reasons)


def test_scam_rules_pass_normal_job():
    desc = ("We are hiring a backend engineer to build REST APIs in Python and FastAPI. You will work with "
            "PostgreSQL, write tests and deploy services with Docker. Health insurance and learning budget included.")
    score, _ = scam_check("Backend Engineer", "Nimbus Labs", desc, contact_email="careers@nimbus.example.com",
                          salary_max=12, min_experience=1)
    assert score < 0.3


# ---------- JD quality ----------
def test_jd_quality_flags_problems():
    score, tips = jd_quality("Looking for a rockstar coder. He will join fast.", ["Python"], None, None, 0, "", False)
    assert score < 50
    assert any("rockstar" in t for t in tips) and any("salary" in t.lower() for t in tips)


# ---------- recommender features ----------
def test_compute_features():
    emb = embed_texts(["python fastapi backend"])[0]
    job = Job(title="Backend Developer", company="X", location="Pune", remote=False, description="python api",
              skills=["Python", "FastAPI", "Docker", "Redis"], min_experience=2, popularity=0,
              posted_at=datetime.now(timezone.utc), embedding=emb)
    f = compute_features(["Python", "FastAPI"], 0.0, "Pune", "Backend Developer", emb, job)
    assert set(f) == set(FEATURES)
    assert f["skill_coverage"] == 0.5
    assert f["exp_ok"] == 0.0 and f["exp_gap"] == -2.0
    assert f["location_fit"] == 1.0
    assert f["semantic_sim"] > 0.99
    assert 0 <= match_percent(f) <= 100
