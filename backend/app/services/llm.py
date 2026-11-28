"""
Thin wrapper around Groq's OpenAI-compatible chat API.

- llm_available()  -> True if GROQ_API_KEY is set
- chat(...)        -> the model's text, or None on any failure (callers then use a non-AI fallback)
- chat_json(...)   -> parsed JSON dict, or None
The LLM NEVER scores or ranks jobs. It only writes text from facts and sources we give it.
"""
import json
import logging
import re

import httpx

from ..config import settings

log = logging.getLogger(__name__)
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"


def llm_available() -> bool:
    return bool(settings.groq_api_key)


def chat(messages: list[dict], max_tokens: int = 900, temperature: float = 0.2, json_mode: bool = False) -> str | None:
    if not llm_available():
        return None
    body = {"model": settings.groq_model, "messages": messages, "temperature": temperature,
            "max_completion_tokens": max_tokens}
    if settings.groq_model.startswith("openai/gpt-oss"):
        body["reasoning_effort"] = "low"  # faster + cheaper; these models "think" before answering
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    try:
        r = httpx.post(GROQ_URL, headers={"Authorization": f"Bearer {settings.groq_api_key}"}, json=body, timeout=40)
        if r.status_code == 429:
            log.warning("Groq rate limit reached")
            return None
        r.raise_for_status()
        content = r.json()["choices"][0]["message"].get("content") or ""
        return content.strip() or None
    except Exception as e:
        log.warning("Groq call failed: %s", e)
        return None


def parse_json(text: str | None) -> dict | None:
    if not text:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, flags=re.S)  # tolerate ```json fences or extra words
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                return None
    return None


def chat_json(messages: list[dict], max_tokens: int = 1800) -> dict | None:
    return parse_json(chat(messages, max_tokens=max_tokens, json_mode=True))


# ---------------------------------------------------------------- match explanation (used by /recommendations)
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
    if not llm_available():
        return template_explanation(job_title, company, exp)
    prompt = (
        "You are a friendly career coach. Using ONLY the facts below, write 2-3 short sentences "
        "telling the candidate why this job fits and the single most useful thing to improve. "
        "Do not invent skills or numbers. Plain text, no markdown.\n\n"
        f"Job: {job_title} at {company}\n"
        f"Job summary: {job_description[:600]}\n"
        f"Match: {exp['match_percent']}%\n"
        f"Skills they have: {', '.join(exp['matched_skills']) or 'none'}\n"
        f"Skills missing: {', '.join(exp['missing_skills']) or 'none'}\n"
        f"Meets experience requirement: {exp['experience_ok']}\n"
    )
    return chat([{"role": "user", "content": prompt}], max_tokens=400, temperature=0.3) \
        or template_explanation(job_title, company, exp)
