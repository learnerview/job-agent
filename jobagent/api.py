import json
import re
from collections import Counter
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .agent import run_agent
from .company import Company, normalize_company_name
from .config import (COMPANY_REGISTRY_PATH, CONTACTS_PATH, DB_PATH, MIN_MONTHLY_STIPEND,
                     NON_POSTING_SOURCES, PACKETS_DIR, ROOT, UPLOAD_MAX_BYTES)
from .contacts import discover_contacts, merge_contacts
from .discovery import build_discovery_service
from .fetch import FetchError, fetch_json
from .forms import autofill, parse_form
from .genai import ai_status, interview_brief
from .ingest import extract_text, profile_from_text
from .jobrisk import assess_job
from .match import is_tech_intern, rank_jobs, score_job
from .outreach import (
    OutreachError,
    SmtpConfig,
    contact_risk,
    create_drafts,
    filter_jobs,
    load_contacts,
    load_targets,
    send_outreach,
    smtp_status,
    target_jobs,
)
from .prospects import DEFAULT_PROSPECT_TITLE, build_prospects
from .rag import ResumeRAG
from .normalize import collect_jobs, job_from_text
from .profile import Profile
from .registry import discover_companies, discover_registry_jobs, import_companies
from .stipend import benchmark_for, job_stipend, meets_stipend
from .store import JobStore
from .web import DEMO_PAGE

STATIC_DIR = Path(__file__).resolve().parent / "static"
APPLICATION_STATUSES = {"ready", "applied", "interview", "offer", "rejected", "archived"}


def _job_payload(job):
    payload = {**asdict(job), "key": job.key}
    payload["risk"] = assess_job(job)
    return payload


def _discovery_jobs(jobs):
    return [job for job in jobs if job.source not in NON_POSTING_SOURCES]


def _eligible_jobs(jobs):
    return filter_jobs(jobs, "India", allow_remote_elsewhere=True)


class PrepareRequest(BaseModel):
    job_key: str | None = Field(default=None, max_length=300)
    description: str | None = Field(default=None, max_length=5000)
    html: str | None = Field(default=None, max_length=100000)
    role: str = Field(default="ai", max_length=50)
    skills: str = Field(default="", max_length=2000)
    min_score: float = Field(default=0.4, ge=0.0, le=1.0)


class OutreachDraftRequest(BaseModel):
    role: str = Field(default="sde", max_length=50)
    location: str = Field(default="India", max_length=120)
    min_score: float = Field(default=0.0, ge=0.0, le=1.0)
    min_stipend: int = Field(default=MIN_MONTHLY_STIPEND, ge=0)
    limit: int = Field(default=10, ge=1, le=100)
    from_jobs: bool = False
    include_remote: bool = True
    contact_email: str = Field(default="", max_length=320)


class OutreachSendRequest(BaseModel):
    ids: list[int] = Field(default_factory=list, max_length=200)
    all: bool = False
    send: bool = False
    limit: int = Field(default=10, ge=1, le=100)
    min_stipend: int = Field(default=MIN_MONTHLY_STIPEND, ge=0)


class RegistryImportRequest(BaseModel):
    path: str = ""


class RegistryDiscoverRequest(BaseModel):
    seed_urls: list[str] = Field(default_factory=list)
    city: str = ""


class RegistryCrawlRequest(BaseModel):
    city: str = ""
    limit: int = Field(default=50, ge=1, le=500)
    max_pages: int = Field(default=6, ge=1, le=50)
    min_stipend: int = Field(default=MIN_MONTHLY_STIPEND, ge=0)


class ContactsDiscoverRequest(BaseModel):
    city: str = ""
    companies: list[str] = Field(default_factory=list)
    limit: int = Field(default=25, ge=1, le=200)
    min_stipend: int = Field(default=MIN_MONTHLY_STIPEND, ge=0)
    min_contact_score: int = Field(default=2, ge=0, le=3)
    save: bool = True


class ProspectRequest(BaseModel):
    city: str = ""
    limit: int = Field(default=200, ge=1, le=1000)
    min_stipend: int = Field(default=MIN_MONTHLY_STIPEND, ge=0)
    title: str = DEFAULT_PROSPECT_TITLE
    companies: list[str] = Field(default_factory=list)
    include_general: bool = False


class ApplicationStatusRequest(BaseModel):
    job_key: str
    status: str


class InterviewRequest(BaseModel):
    job_key: str | None = None
    description: str | None = Field(default=None, max_length=5000)


class DiscoverRequest(BaseModel):
    city: str = ""
    cities: list[str] = Field(default_factory=list)
    role: str = "intern"
    limit: int = Field(default=100, ge=1, le=500)
    include_api: bool = True
    include_ats: bool = True
    include_crawl: bool = False
    include_adzuna: bool = True
    save: bool = True
    internships_only: bool = True


class HtmlRequest(BaseModel):
    html: str = Field(min_length=20, max_length=100000)


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)


def create_app(store_path=DB_PATH, fetcher=fetch_json, profile=None):
    app = FastAPI(title="JobAgent", version="1.0.0")

    @app.middleware("http")
    async def add_security_headers(request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self' 'unsafe-inline'; "
            "style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
            "connect-src 'self'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'",
        )
        if not request.url.path.startswith("/static/"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    store = JobStore(store_path)
    candidate = profile or Profile.load()
    rag = ResumeRAG(store)

    def current_profile():
        return Profile(store.load_profile() or candidate.as_dict())

    @app.get("/", response_class=HTMLResponse)
    def web_app():
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/demo", response_class=HTMLResponse)
    def demo_form():
        return DEMO_PAGE

    @app.get("/health")
    def health():
        return {"status": "ok", "jobs": store.count(), "sources": store.sources(),
                "profile_name": candidate.field("name"), "applications": len(store.applications()),
                "outreach_drafts": store.outreach_count("draft"),
                "outreach_sent": store.outreach_count("sent"),
                "outreach_skipped": store.outreach_count("skipped"),
                "companies": store.company_count(),
                "company_sends": len(store.company_sends(1000)),
                "smtp_configured": smtp_status()["configured"]}

    @app.get("/dashboard")
    def dashboard():
        jobs = _eligible_jobs(_discovery_jobs(store.all_jobs()))
        applications = store.applications()
        contacts = load_contacts()
        entries = store.outreach_entries(None, 8)
        risks = Counter(contact_risk(key, value.get("email", ""))["level"]
                        for key, value in contacts.items())
        posting_risks = Counter()
        liveness = Counter()
        for job in jobs:
            if not is_tech_intern(job):
                continue
            health = assess_job(job)
            posting_risks[health["level"]] += 1
            liveness[health["liveness"]] += 1
        return {
            "stats": {
                "jobs": len(jobs),
                "high_risk_postings": posting_risks.get("high", 0),
                "stale_postings": liveness.get("stale", 0) + liveness.get("closed", 0),
                "posting_risks": dict(posting_risks),
                "liveness": dict(liveness),
                "companies": store.company_count(),
                "contacts": len(contacts),
                "applications": len(applications),
                "drafts": store.outreach_count("draft"),
                "sent": store.outreach_count("sent"),
                "failed": store.outreach_count("failed"),
                "skipped": store.outreach_count("skipped"),
                "company_sends": len(store.company_sends(1000)),
                "contact_risks": dict(risks),
            },
            "sources": [{"name": name, "jobs": count}
                        for name, count in Counter(job.source for job in jobs).most_common()],
            "recent_jobs": [_job_payload(job) for job in jobs[:6]],
            "recent_applications": [{key: value for key, value in item.items()
                                     if key not in {"tailored_tex", "cover_letter", "autofill"}}
                                    for item in applications[:8]],
            "recent_outreach": [{key: item[key] for key in
                                 ("id", "company", "job_title", "contact_email", "status", "sent_at", "updated_at")}
                                for item in entries],
            "profile_name": current_profile().field("name"),
            "ai": ai_status(),
            "smtp": smtp_status(),
        }

    @app.get("/profile")
    def get_profile():
        return current_profile().as_dict()

    @app.put("/profile")
    def update_profile(payload: dict):
        if len(json.dumps(payload)) > 200_000:
            raise HTTPException(status_code=413, detail="Profile exceeds 200 KB")
        return store.save_profile(payload)

    @app.post("/intake")
    async def intake(file: UploadFile = File(...)):
        content = await file.read(UPLOAD_MAX_BYTES + 1)
        if len(content) > UPLOAD_MAX_BYTES:
            raise HTTPException(status_code=413, detail="Upload too large")
        try:
            text = extract_text(file.filename or "", content)
            extracted = profile_from_text(text)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        saved_profile = store.save_profile(extracted)
        store.clear_documents()
        chunks = rag.ingest(text, "resume")
        return {"profile": saved_profile, "chunks": chunks, "characters": len(text)}

    @app.post("/ask")
    def ask(payload: AskRequest):
        return rag.answer(payload.question)

    @app.get("/ai/status")
    def get_ai_status():
        return ai_status()

    @app.post("/ai/interview")
    def ai_interview(payload: InterviewRequest):
        if payload.job_key:
            job = store.find_job(payload.job_key)
            if job is None:
                raise HTTPException(status_code=404, detail="Job not found")
        elif payload.description:
            job = job_from_text(payload.description)
            store.save_jobs([job])
        else:
            raise HTTPException(status_code=400, detail="Provide job_key or description")
        profile = current_profile()
        scored = score_job(job, profile.skills(), profile=profile)
        return {"job": _job_payload(job), "scored": scored,
                **interview_brief(profile, job, scored)}

    @app.post("/refresh")
    def refresh():
        try:
            jobs = collect_jobs(fetcher)
        except FetchError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        return {"saved": store.save_jobs(jobs), "count": store.count()}

    @app.get("/jobs")
    def jobs(role: str = "ai", skills: str = "", min_score: float = 0.4, limit: int = 30,
             offset: int = 0, q: str = "", source: str = "", min_stipend: int = 0,
             remote: bool | None = None):
        if not 0.0 <= min_score <= 1.0 or not 1 <= limit <= 100 or not 0 <= offset <= 10000:
            raise HTTPException(status_code=400, detail="Invalid min_score, limit or offset")
        profile = current_profile()
        selected = [item.strip().lower() for item in skills.split(",") if item.strip()] or profile.skills()
        candidates = _eligible_jobs(_discovery_jobs(store.all_jobs()))
        if source:
            candidates = [job for job in candidates if job.source.lower() == source.lower()]
        if remote is not None:
            candidates = [job for job in candidates if job.remote == remote]
        if q:
            needle = q.lower()
            candidates = [job for job in candidates
                          if needle in " ".join([job.title, job.company, job.location,
                                                 job.description, " ".join(job.tags)]).lower()]
        if min_stipend > 0:
            candidates = [job for job in candidates if meets_stipend(job, min_stipend)["eligible"]]
        ranked = rank_jobs(candidates, role, selected, min_score, 10000, profile=profile)
        total = len(ranked)
        page = ranked[offset:offset + limit]
        results = []
        for item in page:
            fit = {key: value for key, value in item.items() if key != "job"}
            results.append({"job": _job_payload(item["job"]), "score": item["score"],
                            "fit": fit, "covered": item["covered"], "missing": item["missing"],
                            "snippet": item["snippet"]})
        return {"count": len(page), "total": total,
                "sources": [name for name in store.sources() if name not in NON_POSTING_SOURCES],
                "results": results}

    @app.get("/jobs/detail")
    def job_detail(key: str):
        job = store.find_job(key)
        if job is None:
            raise HTTPException(status_code=404, detail="Job not found")
        profile = current_profile()
        scored = score_job(job, profile.skills(), profile=profile)
        application = next((item for item in store.applications() if item["job_key"] == key), None)
        outreach = [item for item in store.outreach_entries(None, 1000) if item["job_key"] == key]
        return {"job": _job_payload(job), "score": scored,
                "stipend": {"monthly": job_stipend(job),
                            "benchmark": benchmark_for(job.company)},
                "application": application,
                "outreach": outreach}

    @app.post("/prepare")
    def prepare(payload: PrepareRequest):
        selected = [item.strip().lower() for item in payload.skills.split(",") if item.strip()]
        try:
            result = run_agent(current_profile(), store, job_key=payload.job_key, role=payload.role,
                               skills=selected or None, min_score=payload.min_score,
                               description=payload.description, html=payload.html, fetcher=fetcher, rag=rag)
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except FetchError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"steps": result["steps"], "summary": result["summary"], "cover_letter": result["cover_letter"],
                "autofill": result["autofill"], "packet": result["packet"], "research": result["research"],
                "rag_sources": result["rag_sources"], "job": asdict(result["job"]), "scored": result["scored"]}

    @app.get("/applications")
    def applications():
        items = store.applications()
        for item in items:
            job = store.find_job(item["job_key"])
            item["job"] = _job_payload(job) if job else None
        return items

    @app.patch("/applications")
    def update_application(payload: ApplicationStatusRequest):
        if payload.status not in APPLICATION_STATUSES:
            raise HTTPException(status_code=400, detail="Invalid application status")
        result = store.update_application_status(payload.job_key, payload.status)
        if result is None:
            raise HTTPException(status_code=404, detail="Application not found")
        return result

    @app.get("/companies")
    def companies(city: str = "", limit: int = 50, offset: int = 0,
                  source: str = "", q: str = ""):
        if not 1 <= limit <= 500 or not 0 <= offset <= 10000:
            raise HTTPException(status_code=400, detail="Invalid limit or offset")
        rows = store.all_companies(city or None, limit + offset, source=source, search=q)
        rows = rows[offset:]
        return {"count": len(rows), "companies": rows}

    @app.get("/contacts")
    def contacts(search: str = "", city: str = "", risk: str = "", limit: int = 250):
        if not 1 <= limit <= 1000 or (risk and risk not in {"low", "medium", "high"}):
            raise HTTPException(status_code=400, detail="Invalid limit or risk filter")
        rows = store.all_companies("", 5000)
        by_name = {normalize_company_name(row["name"]): row for row in rows}
        items, risk_counts = [], Counter()
        for key, value in load_contacts().items():
            company = by_name.get(normalize_company_name(key))
            name = company["name"] if company else key.title()
            if search and search.lower() not in " ".join([name, key, value.get("email", ""),
                                                          company["city"] if company else ""]).lower():
                continue
            if city and (not company or city.lower() not in company["city"].lower()):
                continue
            evaluation = contact_risk(name, value.get("email", ""))
            risk_counts[evaluation["level"]] += 1
            if risk and evaluation["level"] != risk:
                continue
            items.append({"company": name, "email": value.get("email", ""),
                          "name": value.get("name", ""), "type": value.get("type", ""),
                          "source": value.get("source", ""), "notes": value.get("notes", ""),
                          "city": company["city"] if company else "",
                          "careers_url": company["careers_url"] if company else "",
                          "risk": evaluation})
        items.sort(key=lambda item: ({"high": 0, "medium": 1, "low": 2}[item["risk"]["level"]],
                                     item["company"].lower()))
        return {"count": len(items), "risk_counts": dict(risk_counts), "contacts": items[:limit]}

    @app.post("/registry/import")
    def registry_import(payload: RegistryImportRequest):
        path = payload.path or str(COMPANY_REGISTRY_PATH)
        resolved = Path(path).expanduser().resolve()
        if not resolved.is_relative_to(ROOT):
            raise HTTPException(status_code=400, detail="Registry path must be inside the project")
        try:
            saved, parsed = import_companies(store, resolved)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"parsed": parsed, "saved": saved, "path": str(resolved)}

    @app.post("/registry/crawl")
    def registry_crawl(payload: RegistryCrawlRequest):
        result = discover_registry_jobs(store, city=payload.city, limit=payload.limit,
                                        max_pages=payload.max_pages,
                                        min_stipend=payload.min_stipend)
        return {"updated": result["updated"], "saved_jobs": result["saved_jobs"],
                "errors": result["errors"]}

    @app.post("/registry/discover")
    def registry_discover(payload: RegistryDiscoverRequest):
        if not payload.seed_urls:
            raise HTTPException(status_code=400, detail="Provide seed_urls")
        result = discover_companies(store, payload.seed_urls, city=payload.city)
        return result

    @app.post("/contacts/discover")
    def contacts_discover(payload: ContactsDiscoverRequest):
        result = discover_contacts(store, city=payload.city, limit=payload.limit,
                                   min_stipend=payload.min_stipend,
                                   min_score=payload.min_contact_score,
                                   names=payload.companies)
        added = merge_contacts(CONTACTS_PATH, result["found"]) if payload.save else 0
        return {"found": len(result["found"]), "added": added, **result}

    @app.post("/discover")
    def discover(payload: DiscoverRequest):
        cities = payload.cities or ([payload.city] if payload.city else [""])
        jobs, stats, errors, seen = [], [], [], set()
        for city in cities:
            service = build_discovery_service(
                store, city=city, limit=payload.limit, role=payload.role,
                include_api=payload.include_api, include_ats=payload.include_ats,
                include_crawl=payload.include_crawl, include_adzuna=payload.include_adzuna,
                fetcher=fetcher,
            )
            result = service.discover()
            stats.extend([{**entry, "city": city or "all"} for entry in result["stats"]])
            errors.extend([{**entry, "city": city or "all"} for entry in result["errors"]])
            for job in result["jobs"]:
                if job.key not in seen:
                    seen.add(job.key)
                    jobs.append(job)
        if payload.internships_only:
            jobs = [job for job in jobs if is_tech_intern(job)]
        jobs = _eligible_jobs(jobs)
        saved = store.save_jobs(jobs) if payload.save else 0
        return {"jobs": len(jobs), "saved": saved, "stats": stats, "errors": errors}

    @app.get("/company-sends")
    def company_sends(limit: int = 50):
        if not 1 <= limit <= 1000:
            raise HTTPException(status_code=400, detail="Invalid limit")
        rows = store.company_sends(limit)
        return {"count": len(rows), "company_sends": rows}

    @app.get("/outreach")
    def outreach(status: str = "", limit: int = 50):
        if not 1 <= limit <= 200:
            raise HTTPException(status_code=400, detail="Invalid limit")
        entries = store.outreach_entries(status or None, limit)
        for entry in entries:
            entry["contact_risk"] = contact_risk(entry["company"], entry["contact_email"])
        return {"smtp": smtp_status(), "drafts": store.outreach_count("draft"),
                "sent": store.outreach_count("sent"), "failed": store.outreach_count("failed"),
                "skipped": store.outreach_count("skipped"), "companies": store.company_count(),
                "entries": entries}

    @app.get("/outreach/{outreach_id}")
    def outreach_detail(outreach_id: int):
        entry = store.find_outreach(outreach_id)
        if not entry:
            raise HTTPException(status_code=404, detail="Outreach draft not found")
        return entry

    @app.post("/outreach/draft")
    def outreach_draft(payload: OutreachDraftRequest):
        if not 0.0 <= payload.min_score <= 1.0 or not 1 <= payload.limit <= 100:
            raise HTTPException(status_code=400, detail="Invalid min_score or limit")
        if payload.from_jobs:
            jobs = store.all_jobs()
            targets = {}
        else:
            jobs, targets = target_jobs(load_targets())
            store.save_jobs(jobs)
        jobs = filter_jobs(jobs, payload.location, onsite_only=not payload.include_remote,
                           allow_remote_elsewhere=payload.include_remote)
        profile = current_profile()
        ranked = rank_jobs(jobs, payload.role, profile.skills(),
                           payload.min_score, payload.limit, profile=profile)
        selected = [item["job"] for item in ranked]
        try:
            result = create_drafts(current_profile(), store, selected, load_contacts(),
                                   targets, payload.contact_email,
                                   min_stipend=payload.min_stipend)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"count": len(result["drafts"]), **result}

    @app.post("/outreach/prospect")
    def outreach_prospect(payload: ProspectRequest):
        companies = [Company.from_dict(row)
                     for row in store.all_companies(payload.city, payload.limit)]
        wanted = [name.lower() for name in payload.companies if name]
        if wanted:
            companies = [company for company in companies
                         if any(name in company.name.lower() for name in wanted)]
        jobs = build_prospects(companies, load_contacts(), min_stipend=payload.min_stipend,
                               title=payload.title, hr_only=not payload.include_general)
        saved = store.save_jobs(jobs)
        return {"prospects": len(jobs), "saved": saved,
                "companies": [job.company for job in jobs]}

    @app.post("/outreach/send")
    def outreach_send(payload: OutreachSendRequest):
        if not payload.ids and not payload.all:
            raise HTTPException(status_code=400, detail="Provide ids or all=true")
        if payload.ids:
            entries = [entry for entry in (store.find_outreach(outreach_id)
                                           for outreach_id in payload.ids) if entry]
        else:
            entries = store.outreach_entries("draft", payload.limit)
        config = SmtpConfig.from_env(dry_run=not payload.send)
        if payload.send and not config.configured:
            raise HTTPException(status_code=400, detail="SMTP is not configured")
        results = []
        for entry in entries:
            if entry["status"] == "sent":
                results.append({"id": entry["id"], "status": "skipped", "reason": "already sent"})
                continue
            if store.company_already_contacted(entry["company"]):
                store.mark_outreach_skipped(entry["id"], "company already contacted")
                results.append({"id": entry["id"], "status": "skipped", "reason": "company already contacted"})
                continue
            job = store.find_job(entry["job_key"])
            if not job:
                store.mark_outreach_skipped(entry["id"], "job missing for stipend check")
                results.append({"id": entry["id"], "status": "skipped",
                                "reason": "job missing for stipend check"})
                continue
            stipend = meets_stipend(job, payload.min_stipend)
            if not stipend["eligible"]:
                reason = ("stipend below threshold" if stipend["monthly"] is not None
                          else "stipend unknown or below threshold")
                store.mark_outreach_skipped(entry["id"], reason)
                results.append({"id": entry["id"], "status": "skipped", "reason": reason})
                continue
            try:
                result = send_outreach(entry, config=config)
            except OutreachError as exc:
                store.mark_outreach_failed(entry["id"], exc)
                results.append({"id": entry["id"], "status": "failed", "error": str(exc)})
                continue
            if result["status"] == "sent":
                store.mark_outreach_sent(entry["id"])
            results.append({"id": entry["id"], **result})
        return {"results": results}

    @app.get("/packet")
    def packet(key: str):
        safe_key = re.sub(r"[^A-Za-z0-9_.-]", "_", key)
        base = PACKETS_DIR / safe_key
        files = {"resume_tex": base.with_suffix(".tex"), "cover_letter": base.with_suffix(".md"),
                 "autofill_json": base.with_suffix(".json")}
        if not all(path.exists() for path in files.values()):
            raise HTTPException(status_code=404, detail="Packet not found")
        return {name: path.read_text(encoding="utf-8") for name, path in files.items()}

    @app.post("/demo-autofill")
    def demo_autofill(payload: HtmlRequest):
        applications_list = store.applications()
        if applications_list:
            job = store.find_job(applications_list[0]["job_key"])
        else:
            job = None
        if job is None:
            job = job_from_text("AI Engineer at Example Corp\nPython, PyTorch, RAG and FastAPI.")
        profile = current_profile()
        scored = score_job(job, profile.skills(), profile=profile)
        return autofill(parse_form(payload.html), profile, job, scored,
                        f"Dear Hiring Manager, I am applying for the {job.title} role. My skills include "
                        + ", ".join(scored["covered"][:8]) + ".")

    return app


app = create_app()
