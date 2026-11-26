"""
Resume (PDF or TXT) -> structured profile: skills, years of experience, education, location.
"""
import io
import re

from pypdf import PdfReader

from .skills import extract_skills

INDIAN_CITIES = [
    "Bengaluru", "Bangalore", "Mumbai", "Delhi", "New Delhi", "Gurugram", "Gurgaon", "Noida",
    "Hyderabad", "Chennai", "Pune", "Kolkata", "Ahmedabad", "Jaipur", "Chandigarh", "Indore",
    "Kochi", "Coimbatore", "Lucknow", "Bhopal", "Nagpur", "Sonipat", "Vellore", "Thiruvananthapuram",
    "Visakhapatnam", "Mysuru", "Bhubaneswar", "Surat", "Vadodara", "Dehradun", "Faridabad",
]
CITY_ALIASES = {"bangalore": "Bengaluru", "gurgaon": "Gurugram", "new delhi": "Delhi"}

DEGREES = [
    (r"\bph\.?\s?d\b", "PhD"),
    (r"\bm\.?\s?tech\b", "M.Tech"),
    (r"\bmca\b", "MCA"),
    (r"\bmba\b", "MBA"),
    (r"\bm\.?\s?sc\b", "M.Sc"),
    (r"\bb\.?\s?tech\b|bachelor of technology", "B.Tech"),
    (r"\bb\.?\s?e\.?\b(?=\s|,|\()|bachelor of engineering", "B.E."),
    (r"\bbca\b", "BCA"),
    (r"\bb\.?\s?sc\b|bachelor of science", "B.Sc"),
    (r"\bb\.?\s?com\b", "B.Com"),
]


def pdf_to_text(data: bytes) -> str:
    reader = PdfReader(io.BytesIO(data))
    return "\n".join((page.extract_text() or "") for page in reader.pages)


def extract_years_experience(text: str) -> float:
    """Looks for phrases like '3 years of experience' / '2+ yrs experience'. Freshers -> 0."""
    pattern = r"(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years?|yrs?)\s*(?:of\s+)?(?:\w+\s+){0,3}?experience"
    values = [float(m) for m in re.findall(pattern, text, flags=re.I)]
    values = [v for v in values if v <= 40]
    return max(values) if values else 0.0


def extract_education(text: str) -> str:
    for pattern, label in DEGREES:
        if re.search(pattern, text, flags=re.I):
            return label
    return ""


def extract_location(text: str) -> str:
    # Prefer the top of the resume (contact line), then anywhere.
    for chunk in (text[:400], text):
        for city in INDIAN_CITIES:
            if re.search(rf"\b{re.escape(city)}\b", chunk, flags=re.I):
                return CITY_ALIASES.get(city.lower(), city)
    return ""


def guess_preferred_role(text: str) -> str:
    """The second non-empty line of a resume is often a headline like 'AI/ML and Backend Developer'."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    for line in lines[1:4]:
        if 3 <= len(line) <= 60 and re.search(
            r"developer|engineer|analyst|scientist|designer|manager|intern", line, flags=re.I
        ):
            return line
    return ""


def parse_resume(data: bytes, filename: str) -> dict:
    if filename.lower().endswith(".pdf"):
        text = pdf_to_text(data)
    else:
        text = data.decode("utf-8", errors="ignore")
    text = re.sub(r"[ \t]+", " ", text).strip()
    return {
        "resume_text": text,
        "skills": extract_skills(text),
        "years_experience": extract_years_experience(text),
        "education": extract_education(text),
        "location": extract_location(text),
        "preferred_role": guess_preferred_role(text),
    }
