import json
import os
import re
import urllib.request

from .config import GROQ_MODEL, MAX_TEXT_LENGTH, groq_enabled
from .research import company_research


def ai_status():
    enabled = groq_enabled()
    return {
        "enabled": enabled,
        "model": GROQ_MODEL if enabled else "",
        "mode": "groq" if enabled else "grounded-offline",
        "note": "Set GROQ_API_KEY and JOBAGENT_USE_GROQ=true to enable LLM reasoning."
                if not enabled else "Groq is enabled. Generated text is validated and falls back offline.",
    }


def _chat(system, user, max_tokens=900):
    if not groq_enabled():
        return None
    key = os.getenv("GROQ_API_KEY", "").strip()
    if not key:
        return None
    body = json.dumps({
        "model": GROQ_MODEL,
        "max_tokens": max_tokens,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user[:MAX_TEXT_LENGTH]},
        ],
    }).encode("utf-8")
    request = urllib.request.Request(
        "https://api.groq.com/openai/v1/chat/completions",
        data=body,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.loads(response.read(300000).decode("utf-8"))
        return payload["choices"][0]["message"]["content"].strip()
    except Exception:
        return None


def _json_object(text):
    if not text:
        return None
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        return None
    try:
        value = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None


def _strings(value, limit=8):
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if str(item).strip()][:limit]


def _project_stories(profile):
    stories = []
    for project in profile.field("projects", []) or []:
        bullets = [str(item).strip() for item in project.get("bullets", []) if str(item).strip()]
        if not bullets:
            continue
        stories.append({
            "title": str(project.get("name") or "Project"),
            "story": " ".join(bullets[:2]),
            "use_for": ", ".join(str(item) for item in project.get("stack", [])[:4]) or "technical depth",
        })
    return stories[:3]


def _fallback(profile, job, scored, research):
    covered = list(scored.get("covered", []))
    missing = list(scored.get("missing", []))
    focus = missing[:4] or covered[:4] or ["problem solving", "DSA", "system design"]
    score = float(scored.get("score", 0))
    if score >= 0.75:
        verdict = "Strong fit: lead with evidence and prepare to defend depth."
    elif score >= 0.45:
        verdict = "Promising fit: close the highest-signal gaps before the interview."
    else:
        verdict = "Stretch role: use this as a learning target unless the team hires for potential."
    company_note = (research or {}).get("summary") or f"Research {job.company} beyond the job description."
    projects = _project_stories(profile)
    stories = projects or [{
        "title": "Most relevant project",
        "story": "Prepare one project story with context, action, trade-offs and a measurable result.",
        "use_for": "behavioral and technical rounds",
    }]
    questions = [
        f"Walk me through a project where you used {focus[0]}. What trade-off did you make?",
        f"How would you design the core workflow behind {job.title} at {job.company}?",
        "Tell me about a bug or production-style failure you diagnosed. How did you isolate it?",
        "How do you decide between a simple solution and a more scalable one?",
        "Which part of this role do you expect to learn fastest, and how will you ramp up?",
    ]
    if missing:
        questions.insert(1, f"This role mentions {missing[0]}. How would you close that gap quickly?")
    gap_plan = [f"Build one small, testable proof of {item} and add it to your project notes." for item in focus[:3]]
    if missing:
        gap_plan.append("Prepare an honest ramp-up answer; do not claim experience you do not have.")
    return {
        "mode": "grounded-offline",
        "headline": f"{job.title} at {job.company}",
        "fit_summary": f"Fit {round(score * 100)}%. Covered: {', '.join(covered[:5]) or 'none detected'}. "
                       f"Gaps: {', '.join(missing[:5]) or 'none detected'}. {verdict}",
        "company_note": company_note,
        "role_focus": focus,
        "likely_questions": questions[:6],
        "star_stories": stories,
        "gap_plan": gap_plan,
        "questions_to_ask": [
            "What does success look like in the first 60 days?",
            "How does the team balance shipping speed with reliability?",
            "Which technical decision is the team revisiting right now?",
            "How do interns or early-career engineers receive feedback?",
        ],
        "seven_day_plan": [
            "Days 1-2: re-read the role, map every requirement to one concrete example, and tighten the project story.",
            "Days 3-4: build the smallest missing-skill proof and rehearse the design trade-offs aloud.",
            "Days 5-6: run two mock interviews: one DSA round and one project deep-dive.",
            "Day 7: prepare three questions for the interviewer and a concise close.",
        ],
    }


def interview_brief(profile, job, scored, research=None):
    fallback = _fallback(profile, job, scored, research)
    if not groq_enabled():
        return fallback
    notes = research or company_research(job.company, job.title)
    fallback["company_note"] = (notes or {}).get("summary", fallback["company_note"])
    projects = profile.field("projects", []) or []
    project_text = "\n".join(
        f"- {project.get('name')}: {'; '.join(str(item) for item in project.get('bullets', []))}"
        for project in projects
    )
    prompt = f"""Create an interview brief as strict JSON. Use only the facts below; never invent employers,
metrics, skills, or experience. If evidence is thin, say what to practice instead.

Candidate: {profile.field('name')}
Education: {json.dumps(profile.field('education', {}))}
Skills: {', '.join(profile.skills())}
Projects:
{project_text}

Role: {job.title} at {job.company}
Location: {job.location}
Description: {job.description[:4000]}
Match: {json.dumps(scored)}
Public company note: {fallback['company_note']}

Return exactly these keys:
headline, fit_summary, role_focus (array), likely_questions (array), star_stories
(array of objects with title, story, use_for), gap_plan (array), questions_to_ask (array),
seven_day_plan (array). Keep it concise and practical."""
    parsed = _json_object(_chat(
        "You are a grounded technical interview coach. Return valid JSON only. "
        "Every claim must be supported by the supplied profile or job text.",
        prompt,
        1200,
    ))
    if not parsed:
        return fallback
    result = dict(fallback)
    for key in ("headline", "fit_summary", "company_note"):
        if isinstance(parsed.get(key), str) and parsed[key].strip():
            result[key] = parsed[key].strip()
    for key in ("role_focus", "likely_questions", "gap_plan", "questions_to_ask", "seven_day_plan"):
        values = _strings(parsed.get(key))
        if values:
            result[key] = values
    stories = parsed.get("star_stories")
    if isinstance(stories, list):
        cleaned = []
        for story in stories[:3]:
            if not isinstance(story, dict):
                continue
            title = str(story.get("title", "")).strip()
            body = str(story.get("story", "")).strip()
            if title and body:
                cleaned.append({"title": title, "story": body,
                                "use_for": str(story.get("use_for", "")).strip() or "interview"})
        if cleaned:
            result["star_stories"] = cleaned
    result["mode"] = "groq"
    return result
