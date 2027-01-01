import json
import re

from .config import PACKETS_DIR
from .fetch import fetch_json
from .forms import autofill, parse_form
from .match import rank_jobs, score_job
from .normalize import collect_jobs, job_from_text
from .profile import Profile
from .rag import ResumeRAG
from .research import company_research
from .tailor import render_resume_tex, tailored_content
from .web import DEMO_FORM


def _step(steps, name, detail, status="done"):
    steps.append({"step": name, "status": status, "detail": detail})


def run_agent(profile, store, job_key=None, role="ai", skills=None, min_score=0.4,
              description=None, html=None, fetcher=fetch_json, rag=None):
    steps = []
    stored = store.load_profile()
    if stored:
        profile = Profile(stored)
    engine = rag or ResumeRAG(store)
    if description:
        job = job_from_text(description)
        store.save_jobs([job])
        _step(steps, "discover", f"Parsed pasted description: {job.title}")
    elif job_key:
        job = store.find_job(job_key)
        if job is None:
            raise LookupError("Unknown job key")
        _step(steps, "discover", f"Loaded saved posting: {job.title}")
    else:
        jobs = collect_jobs(fetcher)
        saved = store.save_jobs(jobs)
        ranked = rank_jobs(jobs, role, skills or profile.skills(), min_score, 1, profile=profile)
        if not ranked:
            raise LookupError("No matching job in the live feed")
        job = ranked[0]["job"]
        _step(steps, "discover", f"Fetched {saved} live postings; selected {job.title}")

    scored = score_job(job, skills or profile.skills(), profile=profile, role=role)
    _step(steps, "score", f"Fit {scored['score']}; covered {len(scored['covered'])}; missing {len(scored['missing'])}")

    notes = company_research(job.company, job.title)
    engine.ingest(f"{notes['company']} {notes['role']}: {notes['summary']}", "public research")
    sources = engine.retrieve(f"{job.title} {job.company} {' '.join(scored['covered'])}")
    context = "\n".join(item["chunk"] for item in sources)
    _step(steps, "research", f"Retrieved {len(sources)} resume/research chunks; public source: {notes['source'] or 'none'}")

    content = tailored_content(profile, job, scored, context, notes)
    resume_tex = render_resume_tex(profile, job, content, scored)
    _step(steps, "tailor", f"Generated tailored resume and cover letter for {job.company}")

    fields = parse_form(html or DEMO_FORM)
    mapping = autofill(fields, profile, job, scored, content["cover_letter"])
    filled = sum(item["status"] == "filled" for item in mapping)
    _step(steps, "autofill", f"Filled {filled}/{len(mapping)} detected fields")

    safe_key = re.sub(r"[^A-Za-z0-9_.-]", "_", job.key)
    PACKETS_DIR.mkdir(parents=True, exist_ok=True)
    tex_path = PACKETS_DIR / f"{safe_key}.tex"
    cover_path = PACKETS_DIR / f"{safe_key}.md"
    json_path = PACKETS_DIR / f"{safe_key}.json"
    tex_path.write_text(resume_tex, encoding="utf-8")
    cover_path.write_text(content["cover_letter"], encoding="utf-8")
    json_path.write_text(json.dumps(mapping, indent=2), encoding="utf-8")
    store.save_application(job.key, resume_tex, content["cover_letter"], mapping)
    _step(steps, "package", "Saved resume, cover letter and autofill mapping; marked application ready")

    return {"job": job, "scored": scored, "steps": steps, "summary": content["summary"],
            "cover_letter": content["cover_letter"], "autofill": mapping,
            "research": notes, "rag_sources": sources,
            "packet": {"resume_tex": tex_path.name, "cover_letter": cover_path.name,
                       "autofill_json": json_path.name, "job_url": job.url}}
