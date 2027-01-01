import hashlib
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urlparse

from .config import SOURCES
from .job import Job


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        if data.strip():
            self.parts.append(data.strip())

    def text(self):
        return " ".join(self.parts)


def strip_html(raw):
    parser = _Text()
    parser.feed(raw or "")
    return " ".join(parser.text().split())


def safe_url(value):
    parsed = urlparse(value or "")
    return value if parsed.scheme == "https" and parsed.netloc else ""


def iso_timestamp(value):
    text = str(value or "").strip()
    if not text.isdigit():
        return text
    try:
        return datetime.fromtimestamp(int(text), timezone.utc).isoformat(timespec="seconds")
    except (OverflowError, OSError, ValueError):
        return text


def normalize_remoteok(payload):
    jobs = []
    for item in payload[1:]:
        url = safe_url(item.get("url"))
        if not url or not item.get("position"):
            continue
        jobs.append(Job("RemoteOK", str(item.get("id") or item.get("slug")), item["position"].strip(),
                        (item.get("company") or "Unknown").strip(), (item.get("location") or "Remote").strip(),
                        url, str(item.get("date") or ""), strip_html(item.get("description"))[:12000],
                        tuple(str(tag) for tag in item.get("tags") or []),
                        item.get("salary_min"), item.get("salary_max"), True))
    return jobs


def normalize_arbeitnow(payload):
    jobs = []
    for item in payload.get("data", []):
        url = safe_url(item.get("url"))
        if not url or not item.get("title"):
            continue
        jobs.append(Job("Arbeitnow", str(item.get("slug") or url), item["title"].strip(),
                        (item.get("company_name") or "Unknown").strip(), (item.get("location") or "Unknown").strip(),
                        url, iso_timestamp(item.get("created_at")), strip_html(item.get("description"))[:12000],
                        tuple(str(tag) for tag in item.get("tags") or []),
                        None, None, bool(item.get("remote"))))
    return jobs


NORMALIZERS = {"RemoteOK": normalize_remoteok, "Arbeitnow": normalize_arbeitnow}


def collect_jobs(fetcher):
    jobs, seen = [], set()
    for source, url in SOURCES.items():
        for job in NORMALIZERS[source](fetcher(url)):
            if job.key not in seen:
                seen.add(job.key)
                jobs.append(job)
    return jobs


def job_from_text(text, source="Pasted", url=""):
    lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
    if not lines:
        raise ValueError("Job description is empty")
    title = lines[0][:160]
    description = " ".join(lines)
    digest = hashlib.sha1(description.encode("utf-8")).hexdigest()[:12]
    return Job(source, digest, title, "Provided by candidate", "Not specified", safe_url(url),
               "", description[:12000], (), None, None, False)
