"""Recruiter helper: scores a job description (0-100) and suggests improvements."""
import re

BIASED_PHRASES = {
    r"\brockstar\b|\bninja\b|\bguru\b": "Avoid 'rockstar/ninja/guru': it puts off many qualified applicants",
    r"\byoung\b|\byouthful\b|\bfresh blood\b": "Avoid age-related words like 'young' (age discrimination)",
    r"\b(male|female) (candidates )?only\b": "Don't restrict by gender",
    r"\bhe will\b|\bhe should\b|\bhis role\b": "Use 'you' or 'they' instead of 'he'",
    r"\bnative (english )?speaker\b": "Say 'fluent in English' instead of 'native speaker'",
    r"\bgood looking\b|\bpleasing personality\b": "Remove appearance requirements",
}


def jd_quality(description: str, skills: list[str], salary_min, salary_max, min_experience: float,
               location: str, remote: bool) -> tuple[int, list[str]]:
    score, tips = 100, []
    words = len(description.split())
    if words < 80:
        score -= 20
        tips.append(f"Description is short ({words} words). Aim for 150–400 words: responsibilities, team, growth.")
    if len(skills) < 3:
        score -= 20
        tips.append("List at least 3 required skills so we can match candidates accurately.")
    elif len(skills) > 15:
        score -= 10
        tips.append("More than 15 required skills scares people off. Split into 'must have' and 'nice to have'.")
    if not salary_min and not salary_max:
        score -= 15
        tips.append("Add a salary range: postings with salary get noticeably more applications.")
    if not location and not remote:
        score -= 10
        tips.append("Add a location or mark the job as remote.")
    if not re.search(r"responsibilit|you will|what you'll do|role", description, re.I):
        score -= 10
        tips.append("Add a 'What you'll do' section describing day-to-day work.")
    for pattern, tip in BIASED_PHRASES.items():
        if re.search(pattern, description, re.I):
            score -= 10
            tips.append(tip)
    if min_experience >= 3 and re.search(r"fresher|entry[- ]level|intern", description, re.I):
        score -= 5
        tips.append("Says 'fresher/entry level' but requires 3+ years. Please make it consistent.")
    return max(0, score), tips
