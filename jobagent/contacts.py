import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .company import Company
from .config import CONTACTS_PATH, CONTACT_MAX_PAGES, CRAWL_MAX_DEPTH, MIN_MONTHLY_STIPEND
from .crawler import PublicCrawler, host_name, is_career_link
from .fetch import FetchError, fetch_html
from .outreach import extract_emails
from .stipend import benchmark_for, load_benchmarks

CONTACT_HINT = re.compile(r"(contact|career|job|about|team|people|hiring|join)", re.IGNORECASE)
HIRING_LOCAL = re.compile(r"^(hr|careers?|jobs?|talent|recruit|hiring|people|resume)", re.IGNORECASE)
FOUNDER_LOCAL = re.compile(r"^(founders?|co-?founders?|ceo|cto|coo|vp|head|director)", re.IGNORECASE)
GENERAL_LOCAL = re.compile(r"^(info|hello|contact|enquiry|connect|office)", re.IGNORECASE)
BLOCKED_LOCAL = re.compile(r"^(privacy|legal|abuse|security|noreply|no-reply|webmaster|postmaster|"
                           r"unsubscribe|billing|accounts|press|media|spam|support|sales|marketing|"
                           r"grievance)", re.IGNORECASE)
TRACKING_DOMAINS = ("sentry.io", "ingest.sentry.io", "wixpress.com", "bugsnag.com",
                    "rollbar.com", "datadoghq.com", "sentry-cdn.com")
HASH_LOCAL = re.compile(r"^[0-9a-f]{16,}$", re.IGNORECASE)


def _is_tracking_email(email):
    local, domain = email.split("@", 1)
    return (HASH_LOCAL.fullmatch(local) is not None
            or any(domain == blocked or domain.endswith(f".{blocked}")
                   for blocked in TRACKING_DOMAINS))


def _is_contact_link(link):
    text = f"{link.url} {link.text}"
    return bool(CONTACT_HINT.search(text)) and not link.url.lower().startswith(("mailto:", "tel:"))


def _email_score(email):
    local = email.split("@", 1)[0]
    if _is_tracking_email(email) or BLOCKED_LOCAL.search(local):
        return 0
    if HIRING_LOCAL.search(local) or FOUNDER_LOCAL.search(local):
        return 3
    if GENERAL_LOCAL.search(local):
        return 2
    return 1


def discover_contact(company, crawler=None, fetcher=fetch_html, max_pages=CONTACT_MAX_PAGES,
                     min_score=2):
    company = company if isinstance(company, Company) else Company.from_dict(company)
    crawler = crawler or PublicCrawler()
    start = company.careers_url or company.website
    if not start:
        return None
    host = host_name(start)
    try:
        links = crawler.links([start], {host}, max_pages=max_pages, max_depth=CRAWL_MAX_DEPTH,
                              follow=lambda link: _is_contact_link(link) or is_career_link(link))
    except FetchError:
        return None
    pages = [start]
    for link in links:
        if _is_contact_link(link) or is_career_link(link):
            pages.append(link.url)
    best = None
    for page in list(dict.fromkeys(pages))[:max_pages]:
        if not crawler.robots.allowed(page):
            continue
        try:
            html, _ = fetcher(page, {host})
        except FetchError:
            continue
        for email in extract_emails(html):
            score = _email_score(email)
            if score < min_score:
                continue
            if best is None or score > best[0]:
                best = (score, email, page)
    if not best:
        return None
    _, email, page = best
    hiring = _email_score(email) == 3
    return {
        "email": email,
        "name": "HR Team" if hiring else "Hiring Team",
        "type": "hr" if hiring else "general",
        "source": page,
        "notes": "Public email found on the company website. Verify it reaches recruiting before sending.",
    }


def discover_contacts(store, city="", limit=25, min_stipend=MIN_MONTHLY_STIPEND,
                      crawler=None, fetcher=fetch_html, min_score=2, names=None,
                      source="", workers=1):
    benchmarks = load_benchmarks() if min_stipend > 0 else {}
    wanted = [name.lower() for name in (names or []) if name]
    crawler = crawler or PublicCrawler()
    companies, skipped = [], []
    for row in store.all_companies(city or None, limit, source=source):
        company = Company.from_dict(row)
        if wanted and not any(name in company.name.lower() for name in wanted):
            continue
        if min_stipend > 0:
            benchmark = benchmark_for(company.name, benchmarks)
            if benchmark is None or benchmark < min_stipend:
                skipped.append({"company": company.name, "reason": "stipend benchmark below threshold"})
                continue
        companies.append(company)

    def work(company):
        local_crawler = crawler if workers <= 1 else PublicCrawler(delay=getattr(crawler, "delay", 0.4))
        try:
            return company, discover_contact(company, local_crawler, fetcher, min_score=min_score), None
        except Exception as exc:
            return company, None, str(exc)

    if workers > 1:
        with ThreadPoolExecutor(max_workers=workers) as executor:
            results = list(executor.map(work, companies))
    else:
        results = [work(company) for company in companies]

    found, errors = [], []
    for company, contact, error in results:
        if error:
            errors.append({"company": company.name, "error": error})
        elif contact:
            found.append({"company": company.name, **contact})
        else:
            skipped.append({"company": company.name, "reason": "no public email found"})
    return {"found": found, "skipped": skipped, "errors": errors}


def merge_contacts(path, contacts):
    path = Path(path or CONTACTS_PATH)
    existing = {}
    if path.exists():
        payload = json.loads(path.read_text(encoding="utf-8"))
        existing = payload.get("contacts", payload) if isinstance(payload, dict) else {}
    added = 0
    for item in contacts:
        company = item.get("company", "").strip()
        if not company or company in existing:
            continue
        existing[company] = {key: value for key, value in item.items() if key != "company"}
        added += 1
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(existing, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return added
