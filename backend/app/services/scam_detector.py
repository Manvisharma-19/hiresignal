"""
Fake-job detector = clear rules + an ML model.

1. Rules catch India-specific scam patterns (fees, WhatsApp-only contact, crazy pay).
   They also give the user a readable reason.
2. The ML model (TF-IDF + Logistic Regression) is trained on the Kaggle
   "Real or Fake Job Posting" dataset by `python -m scripts.train_scam`.
   If the model file isn't there yet, we use the rules alone.

Final score combines both: score = 1 - (1 - rules) * (1 - model)
"""
import logging
import re
from functools import lru_cache
from pathlib import Path

import joblib

log = logging.getLogger(__name__)
MODEL_PATH = Path(__file__).resolve().parents[2] / "ml_models" / "scam_model.joblib"

PERSONAL_EMAIL = re.compile(r"@(gmail|yahoo|hotmail|outlook|rediffmail|ymail)\.", re.I)

RULES = [
    # (regex, weight, reason shown to user)
    (r"(registration|security|training|joining|processing|refundable)\s+(fee|deposit|charges?|amount)",
     0.6, "Asks candidates to pay a fee or deposit (real employers never do this)"),
    (r"\bpay\s+(rs\.?|inr|₹)\s?\d", 0.5, "Asks candidates to pay money"),
    (r"whats\s?app|telegram", 0.3, "Asks you to contact via WhatsApp/Telegram"),
    (r"no\s+interview|without\s+interview|direct\s+(joining|selection)", 0.35, "Promises a job without an interview"),
    (r"earn\s+(rs\.?|inr|₹)?\s?\d[\d,]*\s*(per|/|a)\s*(day|week)", 0.4, "Unrealistic 'earn per day/week' promises"),
    (r"limited\s+(seats|slots)|hurry|urgent(ly)?\s+hiring.*(fee|pay)", 0.2, "Pressure tactics ('limited seats', 'hurry')"),
    (r"(aadhaar|aadhar|pan\s+card|bank\s+(details|account))", 0.25, "Asks for Aadhaar/PAN/bank details up front"),
    (r"work\s+from\s+home.{0,40}(earn|income)|part[\s-]?time.{0,30}(earn|income)", 0.25, "'Work from home and earn' style wording"),
]


def rule_check(title: str, company: str, description: str, contact_email: str,
               salary_max: float | None, job_type: str, min_experience: float) -> tuple[float, list[str]]:
    text = f"{title}\n{description}".lower()
    score, reasons = 0.0, []
    for pattern, weight, reason in RULES:
        if re.search(pattern, text, flags=re.I):
            score += weight
            reasons.append(reason)
    if contact_email and PERSONAL_EMAIL.search(contact_email):
        score += 0.25
        reasons.append("Recruiter uses a personal email (gmail/yahoo), not a company domain")
    if salary_max and ((job_type == "internship" and salary_max > 15) or (min_experience < 1 and salary_max > 40)):
        score += 0.35
        reasons.append("Salary is unrealistically high for the experience level")
    if len(description.strip()) < 150:
        score += 0.15
        reasons.append("Job description is very short and vague")
    if not company.strip() or company.strip().lower() in {"confidential", "na", "n/a", "company"}:
        score += 0.15
        reasons.append("Company name is missing or hidden")
    return min(score, 1.0), reasons


@lru_cache(maxsize=1)
def _load_model():
    if MODEL_PATH.exists():
        try:
            return joblib.load(MODEL_PATH)
        except Exception as e:
            log.warning("Could not load scam model: %s", e)
    return None


def model_probability(title: str, company: str, description: str) -> float | None:
    model = _load_model()
    if model is None:
        return None
    return float(model.predict_proba([f"{title} {company} {description}"])[0][1])


def scam_check(title: str, company: str, description: str, contact_email: str = "",
               salary_max: float | None = None, job_type: str = "full-time",
               min_experience: float = 0.0) -> tuple[float, list[str]]:
    rule_score, reasons = rule_check(title, company, description, contact_email, salary_max, job_type, min_experience)
    p = model_probability(title, company, description)
    if p is None:
        return round(rule_score, 3), reasons
    if p >= 0.5:
        reasons.append(f"ML model thinks this posting looks fraudulent ({p:.0%} confidence)")
    combined = 1 - (1 - rule_score) * (1 - p)
    return round(combined, 3), reasons
