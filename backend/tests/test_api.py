"""End-to-end API tests: a candidate and a recruiter use the app like real users."""
from tests.conftest import SAMPLE_RESUME, register

GOOD_JOB = {
    "title": "Backend Developer (Python)",
    "company": "Test Corp",
    "location": "Bengaluru",
    "description": "What you'll do: build REST APIs with Python and FastAPI, design PostgreSQL schemas, "
                   "containerize services with Docker and review code. We offer health insurance, mentorship "
                   "and a learning budget. You will collaborate closely with product and design teams.",
    "skills": ["python", "fastapi", "postgres", "docker"],
    "min_experience": 0,
    "salary_min": 6,
    "salary_max": 10,
    "contact_email": "careers@testcorp.example.com",
}


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_sample_jobs_seeded_and_searchable(client):
    r = client.get("/jobs", params={"q": "backend"})
    assert r.status_code == 200
    assert r.json()["total"] > 0
    assert all("backend" in (j["title"] + j["description"]).lower() for j in r.json()["items"])


def test_scam_jobs_are_flagged_in_seed_data(client):
    jobs = client.get("/jobs", params={"size": 100}).json()["items"]
    flagged = [j for j in jobs if j["scam_score"] >= 0.5]
    assert len(flagged) >= 3
    hidden = client.get("/jobs", params={"size": 100, "hide_scams": True}).json()["items"]
    assert all(j["scam_score"] < 0.5 for j in hidden)


def test_auth_flow(client):
    headers = register(client, "auth@test.com")
    assert client.get("/auth/me", headers=headers).json()["email"] == "auth@test.com"
    # duplicate email
    r = client.post("/auth/register", json={"email": "auth@test.com", "password": "secret123", "full_name": "X"})
    assert r.status_code == 400
    # login with form data
    r = client.post("/auth/login", data={"username": "auth@test.com", "password": "secret123"})
    assert r.status_code == 200 and r.json()["access_token"]
    assert client.post("/auth/login", data={"username": "auth@test.com", "password": "wrong"}).status_code == 401
    assert client.get("/auth/me").status_code == 401


def test_candidate_journey(client):
    h = register(client, "cand@test.com", name="Priya")
    # no resume yet -> helpful error
    assert client.get("/recommendations", headers=h).status_code == 400

    r = client.post("/profile/resume", headers=h, files={"file": ("resume.txt", SAMPLE_RESUME, "text/plain")})
    assert r.status_code == 200, r.text
    assert "FastAPI" in r.json()["skills"]

    recs = client.get("/recommendations", headers=h, params={"limit": 10}).json()
    assert len(recs) == 10
    top = recs[0]
    assert 0 <= top["explanation"]["match_percent"] <= 100
    assert top["job"]["scam_score"] < 0.5  # scams never on top
    assert top["explanation"]["matched_skills"]
    scores = [r["rank_score"] for r in recs]
    assert scores == sorted(scores, reverse=True)

    gap = client.get("/recommendations/skill-gap", headers=h).json()
    assert gap["relevant_jobs_considered"] > 0 and gap["suggestions"]

    job_id = top["job"]["id"]
    assert client.get(f"/recommendations/{job_id}/explain", headers=h).json()["text"]

    # feedback: save, and hide another job
    assert client.post("/recommendations/feedback", headers=h, json={"job_id": job_id, "action": "save"}).status_code == 201
    hide_id = recs[1]["job"]["id"]
    client.post("/recommendations/feedback", headers=h, json={"job_id": hide_id, "action": "not_interested"})
    new_ids = [r["job"]["id"] for r in client.get("/recommendations", headers=h, params={"limit": 50}).json()]
    assert hide_id not in new_ids

    # manual profile edit
    r = client.put("/profile", headers=h, json={"skills": ["python", "kubernates"], "location": "Pune"})
    assert r.json()["skills"] == ["Kubernetes", "Python"] and r.json()["location"] == "Pune"


def test_recruiter_journey(client):
    rh = register(client, "rec@test.com", role="recruiter", name="Rita Recruiter")
    ch = register(client, "cand2@test.com", name="Arjun")
    client.post("/profile/resume", headers=ch, files={"file": ("cv.txt", SAMPLE_RESUME, "text/plain")})

    # candidates can't post jobs
    assert client.post("/jobs", headers=ch, json=GOOD_JOB).status_code == 403

    check = client.post("/jobs/check", headers=rh, json=GOOD_JOB).json()
    assert check["score"] >= 70 and "PostgreSQL" in check["detected_skills"]

    r = client.post("/jobs", headers=rh, json=GOOD_JOB)
    assert r.status_code == 201
    job = r.json()
    assert set(job["skills"]) >= {"Python", "FastAPI", "PostgreSQL", "Docker"}
    assert job["scam_score"] < 0.5

    assert [j["id"] for j in client.get("/jobs/mine", headers=rh).json()] == [job["id"]]

    shortlist = client.get(f"/jobs/{job['id']}/shortlist", headers=rh).json()
    assert shortlist and shortlist[0]["explanation"]["matched_skills"]

    # scam posting gets flagged
    scam = {**GOOD_JOB, "title": "Easy job", "description": "Pay a registration fee of Rs 2000. Contact on WhatsApp. "
            "No interview needed, direct joining guaranteed for everyone.", "contact_email": "x@gmail.com"}
    assert client.post("/jobs", headers=rh, json=scam).json()["scam_score"] >= 0.5

    assert client.delete(f"/jobs/{job['id']}", headers=rh).status_code == 204
    assert client.get(f"/jobs/{job['id']}").status_code == 404


def test_bad_upload(client):
    h = register(client, "cand3@test.com")
    r = client.post("/profile/resume", headers=h, files={"file": ("photo.png", b"xx", "image/png")})
    assert r.status_code == 400
