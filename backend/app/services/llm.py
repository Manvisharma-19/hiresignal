"""
Optional LLM (Groq) that turns the structured match facts into 2-3 friendly sentences.
The LLM NEVER decides the score — it only rewrites facts we already computed.
Without GROQ_API_KEY we use a simple template, so the app works fully without it.
"""
import logging

import httpx

from ..config import settings

log = logging.getLogger(__name__)


def template_explanation(job_title: str, company: str, exp: dict) -> str:
    parts = [f"You're a {exp['match_percent']}% match for {job_title} at {company}."]
    if exp["matched_skills"]:
        parts.append(f"You already have {', '.join(exp['matched_skills'][:5])}.")
    if exp["missing_skills"]:
        parts.append(f"To get stronger, learn {', '.join(exp['missing_skills'][:3])}.")
    if not exp["experience_ok"]:
        parts.append("The role asks for more experience than you have, so highlight internships and projects.")
    return " ".join(parts)


def explain_match(job_title: str, company: str, job_description: str, exp: dict) -> str:
    if not settings.groq_api_key:
        return template_explanation(job_title, company, exp)
    prompt = (
        "You are a friendly career coach. Using ONLY the facts below, write 2-3 short sentences "
        "telling the candidate why this job fits and the single most useful thing to improve. "
        "Do not invent skills or numbers.\n\n"
        f"Job: {job_title} at {company}\n"
        f"Job summary: {job_description[:600]}\n"
        f"Match: {exp['match_percent']}%\n"
        f"Skills they have: {', '.join(exp['matched_skills']) or 'none'}\n"
        f"Skills missing: {', '.join(exp['missing_skills']) or 'none'}\n"
        f"Meets experience requirement: {exp['experience_ok']}\n"
    )
    try:
        r = httpx.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {settings.groq_api_key}"},
            json={"model": settings.groq_model, "temperature": 0.3, "max_tokens": 160,
                  "messages": [{"role": "user", "content": prompt}]},
            timeout=15,
        )
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"].strip()
    except Exception as e:
        log.warning("Groq call failed, using template: %s", e)
        return template_explanation(job_title, company, exp)
