"""
Fills the database with SAMPLE jobs (fictional companies) so the app works immediately.

Run:  python -m scripts.seed          (add --reset to delete existing jobs first)

For real data later, use scripts/import_jobs_csv.py with a dataset such as
Kaggle's "LinkedIn Job Postings".
"""
import argparse
import random
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.database import SessionLocal, init_db
from app.models import Interaction, Job
from app.services.embeddings import embed_texts, job_text
from app.services.indexing import prepare_job

COMPANIES = [
    "Nimbus Labs", "Kestrel Analytics", "Bluepeak Fintech", "Orbitly", "Saffron Health Tech",
    "Tessellate AI", "Monsoon Commerce", "Vayu Mobility", "Ledgerline", "Quillbyte",
    "Arcadia Cloud", "Deccan Data Works", "Pixelgrove Studios", "Sarvam Retail Systems",
    "Northstar EdTech", "Copperleaf Logistics", "Indigo Robotics", "Lumen Insurance Tech",
]
CITIES = ["Bengaluru", "Hyderabad", "Pune", "Gurugram", "Noida", "Mumbai", "Chennai", "Delhi", "Kolkata", "Ahmedabad"]

# role -> (core skills, optional skills, what you'll do)
ROLES = {
    "Backend Developer": (["Python", "FastAPI", "PostgreSQL", "REST APIs", "Git"],
                          ["Docker", "Redis", "AWS", "SQLAlchemy", "Unit Testing", "Microservices"],
                          "design and build REST APIs, model data in PostgreSQL, write tests and ship features used by thousands of customers"),
    "Java Backend Engineer": (["Java", "Spring Boot", "MySQL", "REST APIs", "Git"],
                              ["Microservices", "Kafka", "Docker", "AWS", "Unit Testing"],
                              "build scalable Spring Boot microservices, optimise SQL queries and own services end to end"),
    "Node.js Developer": (["JavaScript", "Node.js", "Express.js", "MongoDB", "REST APIs"],
                          ["TypeScript", "Redis", "Docker", "AWS", "GraphQL"],
                          "develop APIs in Node.js and Express, integrate third-party services and improve performance"),
    "Frontend Developer": (["JavaScript", "React", "HTML", "CSS", "Git"],
                           ["TypeScript", "Redux", "Tailwind CSS", "Next.js", "Unit Testing", "Figma"],
                           "build responsive React interfaces, turn Figma designs into reusable components and improve page speed"),
    "Full Stack Developer": (["JavaScript", "React", "Node.js", "SQL", "REST APIs"],
                             ["TypeScript", "PostgreSQL", "Docker", "AWS", "Next.js", "MongoDB"],
                             "own features across the stack, from database schema to React UI, and deploy them to the cloud"),
    "Machine Learning Engineer": (["Python", "Machine Learning", "Scikit-learn", "Pandas", "SQL"],
                                  ["PyTorch", "TensorFlow", "Docker", "MLOps", "AWS", "XGBoost", "Statistics"],
                                  "train and deploy ML models, build feature pipelines and monitor model quality in production"),
    "GenAI Engineer": (["Python", "LLMs", "LangChain", "RAG", "Generative AI"],
                       ["LangGraph", "FastAPI", "Prompt Engineering", "Hugging Face", "Docker", "PostgreSQL"],
                       "build LLM-powered features, design RAG pipelines and evaluate answer quality with automated evals"),
    "NLP Engineer": (["Python", "NLP", "Hugging Face", "PyTorch", "Machine Learning"],
                     ["LLMs", "Scikit-learn", "FastAPI", "Docker", "Deep Learning"],
                     "build text classification, entity extraction and search models for our products"),
    "Data Scientist": (["Python", "Statistics", "Machine Learning", "Pandas", "SQL"],
                       ["Scikit-learn", "XGBoost", "Matplotlib", "Tableau", "Deep Learning", "Spark"],
                       "analyse product data, build predictive models and present insights to business teams"),
    "Data Analyst": (["SQL", "Excel", "Power BI", "Data Analysis", "Statistics"],
                     ["Python", "Tableau", "Pandas", "Communication"],
                     "build dashboards, run SQL analyses and help teams make data-driven decisions"),
    "Data Engineer": (["Python", "SQL", "Spark", "ETL", "Airflow"],
                      ["AWS", "Kafka", "PostgreSQL", "Docker", "GCP"],
                      "build reliable batch and streaming data pipelines and maintain our data warehouse"),
    "DevOps Engineer": (["Linux", "Docker", "Kubernetes", "CI/CD", "AWS"],
                        ["Terraform", "Bash", "Python", "Jenkins", "GitHub Actions", "Nginx"],
                        "automate deployments, manage Kubernetes clusters and improve reliability and monitoring"),
    "Cloud Engineer": (["Azure", "Linux", "Docker", "CI/CD", "Bash"],
                       ["Terraform", "Kubernetes", "Python", "AWS"],
                       "manage cloud infrastructure on Azure, set up CI/CD and keep costs under control"),
    "Android Developer": (["Kotlin", "Android", "Git", "REST APIs"],
                          ["Java", "Firebase", "Unit Testing"],
                          "build and ship features in our Android app used by lakhs of users"),
    "Flutter Developer": (["Flutter", "Dart", "Git", "REST APIs"],
                          ["Firebase", "Android", "iOS"],
                          "build cross-platform mobile apps in Flutter with clean architecture"),
    "QA Automation Engineer": (["Selenium", "Java", "Unit Testing", "Git"],
                               ["Python", "CI/CD", "REST APIs", "Agile"],
                               "write automated UI and API tests and improve release quality"),
    "UI/UX Designer": (["Figma", "UI/UX", "Communication"],
                       ["HTML", "CSS", "Product Management"],
                       "design intuitive user flows, run user research and create high-fidelity prototypes"),
    "Computer Vision Engineer": (["Python", "Computer Vision", "Deep Learning", "PyTorch"],
                                 ["TensorFlow", "Docker", "C++", "MLOps"],
                                 "build image and video models for detection and tracking and optimise them for edge devices"),
}

SCAMS = [
    dict(title="Work From Home Data Entry - Earn Rs 5000 per day", company="Global Placement Services",
         location="", remote=True, job_type="full-time",
         description="Urgent hiring! No interview, direct joining. Earn Rs 5,000 per day from home. "
                     "Pay a refundable registration fee of Rs 1999 to confirm your seat. Limited seats, hurry! "
                     "Contact HR on WhatsApp only.",
         skills=["Excel"], contact_email="hr.globaljobs@gmail.com", salary_min=8, salary_max=60),
    dict(title="Software Developer Intern (Paid Training)", company="TechNova Careers",
         location="Delhi", remote=False, job_type="internship",
         description="Selected students must pay training fee of Rs 4500 before joining. Stipend 50,000 per month. "
                     "Send your Aadhaar and PAN card on Telegram for verification. Direct selection, no interview.",
         skills=["Python", "Java"], contact_email="technova.hiring@yahoo.com", salary_min=6, salary_max=20),
    dict(title="Amazon Product Reviewer - Part Time", company="",
         location="", remote=True, job_type="full-time",
         description="Part-time job, earn income daily by reviewing products. Pay Rs 999 processing fee. WhatsApp now.",
         skills=[], contact_email="reviews.jobs2026@gmail.com", salary_min=None, salary_max=None),
    dict(title="Python Developer - Immediate Joining", company="Confidential",
         location="Mumbai", remote=False, job_type="full-time",
         description="Freshers can apply. Salary 45 LPA. Security deposit of Rs 10,000 required for laptop. "
                     "Share bank account details to process offer letter.",
         skills=["Python", "Django"], contact_email="offer.desk@outlook.com", salary_min=40, salary_max=45),
    dict(title="Online Typing Job for Students", company="Star Work Solutions",
         location="", remote=True, job_type="internship",
         description="Work from home and earn Rs 3000 per week. No experience needed. Joining charges Rs 499 only.",
         skills=[], contact_email="starwork.typing@gmail.com", salary_min=None, salary_max=None),
]


def _description(role: str, company: str, what: str, core: list[str], extra: list[str], exp: float, job_type: str) -> str:
    level = "interns" if job_type == "internship" else ("freshers and early-career engineers" if exp < 1 else f"engineers with {exp:g}+ years of experience")
    return (
        f"{company} is hiring a {role} to join our product engineering team. We are looking for {level}.\n\n"
        f"What you'll do:\n- {what[0].upper() + what[1:]}.\n- Collaborate with product, design and QA in two-week sprints.\n"
        f"- Participate in code reviews and write clear documentation.\n\n"
        f"Requirements:\n- Strong hands-on experience with {', '.join(core)}.\n"
        + (f"- Nice to have: {', '.join(extra)}.\n" if extra else "")
        + "- Good problem-solving skills and a bias for ownership.\n\n"
        "What we offer: health insurance, learning budget, flexible hours and a supportive team."
    )


def generate_jobs(n_per_role: int = 5, seed_value: int = 42) -> list[dict]:
    rng = random.Random(seed_value)
    now = datetime.now(timezone.utc)
    out = []
    for role, (core, optional, what) in ROLES.items():
        for _ in range(n_per_role):
            company = rng.choice(COMPANIES)
            job_type = "internship" if rng.random() < 0.2 else "full-time"
            exp = 0.0 if job_type == "internship" else rng.choice([0, 0, 1, 2, 3, 5])
            extra = rng.sample(optional, k=min(len(optional), rng.randint(1, 3)))
            remote = rng.random() < 0.25
            title = (f"{role} Intern" if job_type == "internship"
                     else (f"Senior {role}" if exp >= 5 else (f"Junior {role}" if exp == 0 and rng.random() < 0.5 else role)))
            base = 4 + exp * 3.5 + (3 if "AI" in role or "Machine" in role else 0)
            salary_min, salary_max = ((None, None) if rng.random() < 0.2 else
                                      ((round(rng.uniform(1.2, 3.6), 1),) * 2 if job_type == "internship"
                                       else (round(base, 1), round(base * rng.uniform(1.3, 1.7), 1))))
            domain = company.lower().replace(" ", "") + ".example.com"
            out.append(dict(
                title=title, company=company, location="" if remote and rng.random() < 0.5 else rng.choice(CITIES),
                remote=remote, job_type=job_type, min_experience=float(exp),
                description=_description(role, company, what, core, extra, exp, job_type),
                skills=core + extra, salary_min=salary_min, salary_max=salary_max,
                contact_email=f"careers@{domain}", apply_url=f"https://{domain}/careers",
                posted_at=now - timedelta(days=rng.randint(0, 45), hours=rng.randint(0, 23)),
            ))
    for s in SCAMS:
        out.append({**s, "min_experience": 0.0, "apply_url": "",
                    "posted_at": now - timedelta(days=rng.randint(0, 10))})
    return out


def seed(db: Session, reset: bool = False) -> int:
    if reset:
        db.execute(delete(Interaction))
        db.execute(delete(Job))
        db.commit()
    jobs = [prepare_job(Job(**d), embed=False) for d in generate_jobs()]
    vectors = embed_texts([job_text(j.title, j.skills, j.description) for j in jobs])  # one batch = fast
    for j, v in zip(jobs, vectors):
        j.embedding = v
    db.add_all(jobs)
    db.commit()
    return len(jobs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true", help="delete all jobs first")
    args = parser.parse_args()
    init_db()
    with SessionLocal() as db:
        print(f"Inserted {seed(db, reset=args.reset)} sample jobs.")
