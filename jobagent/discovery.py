import os
from typing import Protocol
from urllib.parse import urlencode

from .ats import AtsRegistry
from .company import Company, company_key
from .config import ATS_BOARDS_PATH, CRAWL_MAX_PAGES
from .crawler import PublicCrawler
from .fetch import FetchError, fetch_json
from .job import Job
from .match import is_tech_intern
from .normalize import collect_jobs, safe_url, strip_html
from .outreach import filter_jobs
from .registry import crawl_company_jobs, import_ats_boards


class JobSource(Protocol):
    name: str

    def fetch(self):
        ...


class ApiJobSource:
    name = "APIs"

    def __init__(self, fetcher=fetch_json):
        self.fetcher = fetcher

    def fetch(self):
        return collect_jobs(self.fetcher)


class AtsJobSource:
    name = "ATS"

    def __init__(self, companies, registry=None):
        self.companies = companies
        self.registry = registry or AtsRegistry()

    def fetch(self):
        jobs = []
        for company in self.companies:
            try:
                jobs.extend(self.registry.fetch_company(company))
            except FetchError:
                continue
        return jobs


class CrawlJobSource:
    name = "Crawl"

    def __init__(self, companies, crawler=None, max_pages=CRAWL_MAX_PAGES):
        self.companies = companies
        self.crawler = crawler or PublicCrawler()
        self.max_pages = max_pages

    def fetch(self):
        jobs = []
        for company in self.companies:
            jobs.extend(crawl_company_jobs(company, self.crawler, self.max_pages))
        return jobs


class AdzunaSource:
    name = "Adzuna"
    host = "api.adzuna.com"

    def __init__(self, role="intern", locations=(), pages=2, fetcher=fetch_json):
        self.role = role
        self.locations = tuple(locations) or ("India",)
        self.pages = max(1, pages)
        self.fetcher = fetcher

    @property
    def available(self):
        return bool(os.getenv("ADZUNA_APP_ID") and os.getenv("ADZUNA_APP_KEY"))

    def _url(self, location, page):
        query = urlencode({
            "app_id": os.getenv("ADZUNA_APP_ID", ""),
            "app_key": os.getenv("ADZUNA_APP_KEY", ""),
            "what": self.role,
            "where": location,
            "results_per_page": 50,
            "content-type": "application/json",
        })
        return f"https://api.adzuna.com/v1/api/jobs/in/search/{page}?{query}"

    def fetch(self):
        if not self.available:
            return []
        jobs = []
        for location in self.locations:
            for page in range(1, self.pages + 1):
                try:
                    payload = self.fetcher(self._url(location, page), {self.host})
                except FetchError:
                    break
                results = payload.get("results", [])
                if not results:
                    break
                for item in results:
                    url = safe_url(item.get("redirect_url"))
                    title = str(item.get("title", "")).strip()
                    if not url or not title:
                        continue
                    company = str((item.get("company") or {}).get("display_name") or "Unknown").strip()
                    place = str((item.get("location") or {}).get("display_name") or location).strip()
                    description = strip_html(item.get("description", ""))[:12000]
                    tags = tuple(str((item.get("category") or {}).get("label") or "").split(","))
                    tags = tuple(tag.strip() for tag in tags if tag.strip())
                    jobs.append(Job("Adzuna", str(item.get("id") or url), title, company, place, url,
                                    str(item.get("created") or ""), description, tags,
                                    item.get("salary_min"), item.get("salary_max"),
                                    "remote" in f"{place} {title} {description}".lower()))
        return jobs


class DiscoveryService:
    def __init__(self, sources):
        self.sources = list(sources)

    def discover(self):
        jobs, errors, stats = [], [], []
        for source in self.sources:
            try:
                found = source.fetch()
            except Exception as exc:
                errors.append({"source": source.name, "error": str(exc)})
                stats.append({"source": source.name, "jobs": 0, "error": True})
                continue
            jobs.extend(found)
            stats.append({"source": source.name, "jobs": len(found), "error": False})
        unique, seen = [], set()
        for job in jobs:
            key = job.key
            secondary = (company_key(job.company), job.title.lower().strip(), job.url)
            if key in seen or secondary in seen:
                continue
            seen.add(key)
            seen.add(secondary)
            unique.append(job)
        return {"jobs": unique, "stats": stats, "errors": errors}


def harvest_ats_boards(store, path=ATS_BOARDS_PATH, limit=100, source=None,
                       internships_only=True):
    imported = import_ats_boards(store, path)
    companies = [Company.from_dict(row) for row in
                 store.all_companies("", limit, prioritize_routes=True)]
    companies = [company for company in companies
                 if company.ats in {"greenhouse", "lever", "ashby", "workable", "smartrecruiters",
                                     "recruitee"}
                 and company.ats_token][:limit]
    job_source = source or AtsJobSource(companies)
    result = DiscoveryService([job_source]).discover()
    jobs = result["jobs"]
    if internships_only:
        jobs = [job for job in jobs if is_tech_intern(job)]
    jobs = filter_jobs(jobs, "India", allow_remote_elsewhere=True)
    saved = store.save_jobs(jobs)
    return {"imported": imported, "boards": len(companies), "fetched": len(result["jobs"]),
            "in_scope": len(jobs), "saved": saved, "stats": result["stats"],
            "errors": result["errors"]}


def build_discovery_service(store, city="", limit=100, role="intern", include_api=True,
                            include_ats=True, include_crawl=False, include_adzuna=True,
                            fetcher=fetch_json, crawler=None, ats=None):
    companies = [Company.from_dict(row) for row in
                 store.all_companies(city, limit, prioritize_routes=True)]
    companies = [company for company in companies
                 if company.ats or company.ats_token or company.careers_url]
    sources = []
    if include_api:
        sources.append(ApiJobSource(fetcher))
    if include_ats:
        sources.append(AtsJobSource(companies, ats or AtsRegistry(fetcher=fetcher)))
    if include_crawl:
        sources.append(CrawlJobSource(companies, crawler or PublicCrawler(), CRAWL_MAX_PAGES))
    if include_adzuna:
        adzuna = AdzunaSource(role=role, locations=(city,) if city else ("India",), fetcher=fetcher)
        if adzuna.available:
            sources.append(adzuna)
    return DiscoveryService(sources)
