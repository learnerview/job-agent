import csv
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlparse

from .ats import AtsRegistry
from .company import Company, company_key, india_location
from .config import (ATS_BOARDS_PATH, COMPANY_REGISTRY_PATH, CRAWL_MAX_DEPTH,
                     CRAWL_MAX_JOBS_PER_COMPANY, CRAWL_MAX_PAGES, MIN_MONTHLY_STIPEND)
from .crawler import PublicCrawler, host_name, is_career_link, is_job_link
from .fetch import FetchError
from .job import Job
from .match import ALIASES
from .stipend import benchmark_for, load_benchmarks


def load_companies(path=COMPANY_REGISTRY_PATH):
    path = Path(path)
    if not path.exists():
        return []
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
    else:
        payload = json.loads(path.read_text(encoding="utf-8"))
        rows = payload.get("companies", payload) if isinstance(payload, dict) else payload
    companies = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        if isinstance(row.get("tags"), str):
            row = {**row, "tags": [part.strip() for part in row["tags"].split(",") if part.strip()]}
        company = Company.from_dict(row)
        if company.name:
            companies.append(company)
    return companies


def import_companies(store, path=COMPANY_REGISTRY_PATH):
    companies = load_companies(path)
    return store.save_companies(companies), len(companies)


SUPPORTED_ATS = {"greenhouse", "lever", "ashby", "workable", "smartrecruiters", "recruitee"}


def import_ats_boards(store, path=ATS_BOARDS_PATH):
    path = Path(path)
    if not path.exists():
        return {"rows": 0, "matched": 0, "updated": 0, "path": str(path)}
    existing = {company_key(row["name"]): row for row in store.all_companies("", 100000)}
    updates = {}
    rows = matched = 0
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            rows += 1
            ats = str(row.get("ats") or "").strip().lower()
            token = str(row.get("slug") or "").strip()
            name = str(row.get("company_name") or "").strip()
            if ats not in SUPPORTED_ATS or not token or not name:
                continue
            key = company_key(name)
            current = existing.get(key)
            if not current:
                continue
            matched += 1
            if current.get("ats") == ats and current.get("ats_token") == token:
                continue
            data = dict(current)
            data["ats"] = ats
            data["ats_token"] = token
            data["careers_url"] = data.get("careers_url") or str(row.get("board_url") or "").strip()
            data["source"] = data.get("source") or "ats-board-import"
            data["tags"] = list(data.get("tags") or [])
            updates[key] = Company.from_dict(data)
    saved = store.save_companies(list(updates.values())) if updates else 0
    return {"rows": rows, "matched": matched, "updated": saved, "path": str(path)}


GENERIC_TITLES = {
    "skip to main content", "open positions", "view open positions", "view all openings",
    "explore careers", "search jobs", "search and apply", "hiring process", "internships & co-ops",
    "internships and co-ops", "software engineering", "engineering", "students", "benefits",
    "culture", "life at freshworks", "see next steps", "read more", "learn more", "apply",
    "apply now", "view", "details", "jobs", "job", "teams", "careers", "open roles",
}
JOB_PATH = re.compile(r"/(?:job|jobs|opening|openings|vacanc(?:y|ies)|position|positions)/[^/]+",
                      re.IGNORECASE)
NON_INDIA_TITLE = re.compile(
    r"\b(Houston|Toronto|California|Chicago|Washington|New York|London|Dublin|Singapore|Sydney|"
    r"Seattle|San Francisco|Austin|Boston|Atlanta|Charlotte|Phoenix|Tampa|Dallas|Jersey City|"
    r"St\. Louis|Minneapolis|Salt Lake City|Paris|Berlin|Zurich|Z\u00fcrich|Bagnolet|Hamburg|"
    r"Roosendaal|Beverwijk|St\. Gallen)\b", re.IGNORECASE)


def _clean_title(text, url):
    title = " ".join(str(text or "").split())
    if (len(title) < 4 or title.lower() in GENERIC_TITLES
            or title.lower().startswith(("skip to", "view all", "explore ", "opens in a new tab"))):
        title = ""
    if not title:
        title = re.sub(r"[-_/]+", " ", Path(urlparse(url).path).stem).strip()
    if len(title) < 4 or title.isdigit() or title.lower() in GENERIC_TITLES:
        return ""
    return title[:160]


def _specific_job_link(link):
    parsed = urlparse(link.url)
    if JOB_PATH.search(parsed.path):
        return True
    return bool(re.search(r"(?:job|position|opening)[_-]?id=", parsed.query, re.IGNORECASE))


def _tags(text):
    lower = text.lower()
    return tuple(skill for skill in ALIASES
                 if re.search(r"(?<![a-z0-9])" + re.escape(skill) + r"(?![a-z0-9])", lower))


def crawl_company_jobs(company, crawler=None, max_pages=CRAWL_MAX_PAGES):
    crawler = crawler or PublicCrawler()
    start = company.careers_url or company.website
    if not start:
        return []
    host = host_name(start)
    links = [link for link in crawler.job_links([start], {host}, max_pages=max_pages,
                                                max_depth=CRAWL_MAX_DEPTH)
             if _specific_job_link(link)]
    jobs = []
    for link in links[:CRAWL_MAX_JOBS_PER_COMPANY]:
        title = _clean_title(link.text, link.url)
        if not title:
            continue
        try:
            text = crawler.page_text(link.url, {host})
        except FetchError:
            continue
        description = text[:12000]
        jobs.append(Job(
            "Crawl", hashlib.sha1(link.url.encode("utf-8")).hexdigest()[:12],
            title, company.name, india_location(company.city),
            link.url, "", description, _tags(f"{link.text} {description}"),
            None, None, "remote" in f"{company.city} {description}".lower(),
        ))
    return jobs


def enrich_company(company, crawler=None, ats=None, max_pages=CRAWL_MAX_PAGES):
    crawler = crawler or PublicCrawler()
    ats = ats or AtsRegistry()
    start = company.careers_url or company.website
    if not start:
        return company, False
    adapter, token = ats.detect(start)
    if adapter:
        company.ats = adapter.name
        company.ats_token = token
        return company, True
    host = host_name(start)
    try:
        links = crawler.links([start], {host}, max_pages=max_pages, max_depth=CRAWL_MAX_DEPTH,
                              follow=lambda link: is_job_link(link) or is_career_link(link))
    except FetchError:
        return company, False
    try:
        external = crawler.external_links(start)
    except FetchError:
        external = []
    for link in list(links) + external:
        adapter, token = ats.detect(link.url)
        if adapter:
            company.ats = adapter.name
            company.ats_token = token
            company.careers_url = link.url
            return company, True
    career_links = [link for link in links if is_career_link(link)]
    if career_links:
        company.careers_url = career_links[0].url
        return company, True
    return company, False


def crawl_registry(store, city="", limit=50, crawler=None, ats=None, max_pages=CRAWL_MAX_PAGES,
                   names=None, min_stipend=MIN_MONTHLY_STIPEND, benchmarks=None):
    crawler = crawler or PublicCrawler()
    ats = ats or AtsRegistry()
    companies = [Company.from_dict(row) for row in
                 store.all_companies(city, limit, prioritize_routes=True)]
    companies = [company for company in companies
                 if company.ats or company.ats_token or company.careers_url]
    wanted = [name.lower() for name in (names or []) if name]
    if wanted:
        companies = [company for company in companies
                     if any(name in company.name.lower() for name in wanted)]
    if min_stipend > 0:
        benchmarks = benchmarks if benchmarks is not None else load_benchmarks()
        companies = [company for company in companies
                     if (benchmark_for(company.name, benchmarks) or 0) >= min_stipend]
    updated, jobs, errors = [], [], []
    for company in companies:
        try:
            enriched, changed = enrich_company(company, crawler, ats, max_pages)
            if changed:
                store.save_companies([enriched])
                updated.append(enriched.as_dict())
            if enriched.ats and enriched.ats_token:
                adapter = ats.adapter(enriched.ats)
                if adapter:
                    try:
                        jobs.extend(adapter.fetch_jobs(enriched, enriched.ats_token))
                    except FetchError:
                        pass
            elif enriched.careers_url or enriched.website:
                jobs.extend(crawl_company_jobs(enriched, crawler, max_pages))
        except FetchError as exc:
            errors.append({"company": company.name, "error": str(exc)})
    return {"updated": updated, "jobs": jobs, "errors": errors}


def discover_companies(store, seed_urls, city="", crawler=None):
    crawler = crawler or PublicCrawler()
    companies, errors = [], []
    for seed_url in seed_urls:
        try:
            links = crawler.external_links(seed_url)
        except FetchError as exc:
            errors.append({"seed": seed_url, "error": str(exc)})
            continue
        for link in links:
            name = " ".join(link.text.split())[:160]
            if len(name) < 2:
                continue
            companies.append(Company(name=name, website=link.url, city=city,
                                     source=seed_url, notes="Discovered from a public directory page."))
    saved = store.save_companies(companies)
    return {"saved": saved, "companies": [company.as_dict() for company in companies], "errors": errors}


def discover_registry_jobs(store, city="", limit=50, crawler=None, ats=None,
                           max_pages=CRAWL_MAX_PAGES, names=None,
                           min_stipend=MIN_MONTHLY_STIPEND, benchmarks=None):
    result = crawl_registry(store, city=city, limit=limit, crawler=crawler, ats=ats,
                            max_pages=max_pages, names=names, min_stipend=min_stipend,
                            benchmarks=benchmarks)
    saved = store.save_jobs(result["jobs"])
    return {"saved_jobs": saved, "updated": len(result["updated"]),
            "jobs": [job.key for job in result["jobs"]], "errors": result["errors"]}
