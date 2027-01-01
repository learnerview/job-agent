import re
from abc import ABC, abstractmethod

from .company import Company
from .fetch import fetch_json
from .job import Job
from .normalize import safe_url, strip_html


class AtsAdapter(ABC):
    name = ""
    hosts = set()

    def __init__(self, fetcher=fetch_json):
        self.fetcher = fetcher

    def _json(self, url):
        return self.fetcher(url, self.hosts)

    @abstractmethod
    def token_from_url(self, url):
        raise NotImplementedError

    @abstractmethod
    def board_url(self, token):
        raise NotImplementedError

    @abstractmethod
    def fetch_jobs(self, company, token):
        raise NotImplementedError

    @staticmethod
    def _tags(*values):
        tags = []
        for value in values:
            if isinstance(value, (list, tuple)):
                parts = value
            else:
                parts = [value]
            for part in parts:
                text = str(part or "").strip()
                if text and text not in tags:
                    tags.append(text)
        return tuple(tags)

    @staticmethod
    def _remote(location, description, explicit=False):
        if explicit:
            return True
        location_text = (location or "").lower()
        if "hybrid" in location_text:
            return False
        if "remote" in location_text or "work from home" in location_text:
            return True
        text = f"{location} {description}".lower()
        return any(phrase in text for phrase in (
            "fully remote", "100% remote", "remote position", "remote role",
            "remote internship", "remote opportunity", "remote-based",
            "remote based", "remote within", "work from home", "telecommute",
            "virtual internship",
        ))


class GreenhouseAdapter(AtsAdapter):
    name = "greenhouse"
    hosts = {"boards-api.greenhouse.io", "boards.greenhouse.io", "job-boards.greenhouse.io"}

    def token_from_url(self, url):
        match = re.search(r"(?:boards|job-boards)\.greenhouse\.io/([^/?#]+)", url or "")
        if match and match.group(1) not in {"embed", "job_board"}:
            return match.group(1)
        match = re.search(r"boards-api\.greenhouse\.io/v1/boards/([^/?#]+)", url or "")
        return match.group(1) if match else ""

    def board_url(self, token):
        return f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true"

    def fetch_jobs(self, company, token):
        payload = self._json(self.board_url(token))
        jobs = []
        for item in payload.get("jobs", []):
            url = safe_url(item.get("absolute_url"))
            title = str(item.get("title", "")).strip()
            if not url or not title:
                continue
            location = ((item.get("location") or {}).get("name") or "").strip()
            description = strip_html(item.get("content", ""))[:12000]
            jobs.append(Job("Greenhouse", f"{token}:{item.get('id')}", title, company.name,
                            location or company.city or "Not specified", url,
                            str(item.get("updated_at") or item.get("created_at") or ""), description,
                            self._tags(location, company.tags), None, None,
                            self._remote(location, description)))
        return jobs


class LeverAdapter(AtsAdapter):
    name = "lever"
    hosts = {"api.lever.co", "jobs.lever.co"}

    def token_from_url(self, url):
        match = re.search(r"jobs\.lever\.co/([^/?#]+)", url or "")
        if match and match.group(1) != "apply":
            return match.group(1)
        match = re.search(r"api\.lever\.co/v0/postings/([^/?#]+)", url or "")
        return match.group(1) if match else ""

    def board_url(self, token):
        return f"https://api.lever.co/v0/postings/{token}?mode=json"

    def fetch_jobs(self, company, token):
        payload = self._json(self.board_url(token))
        jobs = []
        for item in payload if isinstance(payload, list) else []:
            categories = item.get("categories") or {}
            url = safe_url(item.get("hostedUrl"))
            title = str(item.get("text", "")).strip()
            if not url or not title:
                continue
            location = str(categories.get("location") or "").strip()
            description = str(item.get("descriptionPlain") or item.get("description") or "")
            description = strip_html(description)[:12000]
            tags = self._tags(categories.get("team"), categories.get("commitment"), company.tags)
            jobs.append(Job("Lever", f"{token}:{item.get('id')}", title, company.name,
                            location or company.city or "Not specified", url,
                            str(item.get("createdAt") or ""), description, tags, None, None,
                            self._remote(location, description)))
        return jobs


class AshbyAdapter(AtsAdapter):
    name = "ashby"
    hosts = {"api.ashbyhq.com", "jobs.ashbyhq.com"}

    def token_from_url(self, url):
        match = re.search(r"jobs\.ashbyhq\.com/([^/?#]+)", url or "")
        if match and match.group(1) not in {"job", "embed"}:
            return match.group(1)
        match = re.search(r"api\.ashbyhq\.com/posting-api/job-board/([^/?#]+)", url or "")
        return match.group(1) if match else ""

    def board_url(self, token):
        return f"https://api.ashbyhq.com/posting-api/job-board/{token}"

    def fetch_jobs(self, company, token):
        payload = self._json(self.board_url(token))
        jobs = []
        for item in payload.get("jobs", []):
            url = safe_url(item.get("jobUrl"))
            title = str(item.get("title", "")).strip()
            if not url or not title:
                continue
            location = str(item.get("location") or "").strip()
            description = strip_html(item.get("descriptionHtml", ""))[:12000]
            tags = self._tags(item.get("employmentType"), item.get("department"), company.tags)
            jobs.append(Job("Ashby", f"{token}:{item.get('id')}", title, company.name,
                            location or company.city or "Not specified", url,
                            str(item.get("publishedAt") or ""), description, tags, None, None,
                            self._remote(location, description, bool(item.get("isRemote")))))
        return jobs


class SmartRecruitersAdapter(AtsAdapter):
    name = "smartrecruiters"
    hosts = {"api.smartrecruiters.com", "careers.smartrecruiters.com", "jobs.smartrecruiters.com"}

    def token_from_url(self, url):
        match = re.search(r"(?:careers|jobs)\.smartrecruiters\.com/([^/?#]+)", url or "")
        return match.group(1) if match else ""

    def board_url(self, token):
        return f"https://api.smartrecruiters.com/v1/companies/{token}/postings?limit=100"

    def fetch_jobs(self, company, token):
        payload = self._json(self.board_url(token))
        jobs = []
        for item in payload.get("content", []):
            item_id = item.get("id")
            title = str(item.get("name", "")).strip()
            if not item_id or not title:
                continue
            location = item.get("location") or {}
            if not isinstance(location, dict):
                location = {"city": str(location)}
            location_text = ", ".join(str(part) for part in (
                location.get("city"), location.get("region"), location.get("country")) if part)
            department = (item.get("department") or {}).get("label", "")
            employment = (item.get("typeOfEmployment") or {}).get("label", "")
            job_ad = item.get("jobAd") if isinstance(item.get("jobAd"), dict) else {}
            sections = job_ad.get("sections") if isinstance(job_ad.get("sections"), dict) else {}
            description = strip_html((sections.get("jobDescription") or {}).get("text", ""))[:12000]
            jobs.append(Job("SmartRecruiters", f"{token}:{item_id}", title,
                            str((item.get("company") or {}).get("name") or company.name),
                            location_text or company.city or "Not specified",
                            f"https://jobs.smartrecruiters.com/{token}/{item_id}",
                            str(item.get("releasedDate") or ""), description,
                            self._tags(department, employment, company.tags), None, None,
                            self._remote(location_text, description, bool(location.get("remote")))))
        return jobs


class WorkableAdapter(AtsAdapter):
    name = "workable"
    hosts = {"apply.workable.com", "www.workable.com"}

    def token_from_url(self, url):
        match = re.search(r"apply\.workable\.com/([^/?#]+)", url or "")
        if match and match.group(1) not in {"api", "j"}:
            return match.group(1)
        return ""

    def board_url(self, token):
        return f"https://apply.workable.com/api/v1/widget/accounts/{token}?details=true"

    def fetch_jobs(self, company, token):
        payload = self._json(self.board_url(token))
        jobs = []
        for item in payload.get("jobs", []):
            url = safe_url(item.get("url") or item.get("shortlink") or item.get("application_url"))
            title = str(item.get("title", "")).strip()
            if not url or not title:
                continue
            location = item.get("location") or {}
            if not isinstance(location, dict):
                location = {"city": str(location)}
            location_text = ", ".join(str(part) for part in (
                location.get("city"), location.get("region"), location.get("country")) if part)
            description = strip_html(item.get("description", ""))[:12000]
            jobs.append(Job("Workable", f"{token}:{item.get('id') or item.get('shortcode')}", title,
                            company.name, location_text or company.city or "Not specified", url,
                            str(item.get("created_at") or ""), description,
                            self._tags(location_text, company.tags), None, None,
                            self._remote(location_text, description, bool(location.get("telecommuting")))))
        return jobs


class RecruiteeAdapter(AtsAdapter):
    name = "recruitee"
    hosts = {"recruitee.com"}

    def token_from_url(self, url):
        match = re.search(r"https://([a-z0-9-]+)\.recruitee\.com(?:/|$)", url or "", re.IGNORECASE)
        return match.group(1).lower() if match else ""

    def board_url(self, token):
        return f"https://{token.lower()}.recruitee.com/api/offers/"

    def fetch_jobs(self, company, token):
        token = token.lower()
        payload = self.fetcher(self.board_url(token), {f"{token}.recruitee.com"})
        jobs = []
        for item in payload.get("offers", []) if isinstance(payload, dict) else []:
            url = safe_url(item.get("careers_url") or item.get("careers_apply_url"))
            title = str(item.get("title", "")).strip()
            if not url or not title:
                continue
            location = str(item.get("location") or "").strip()
            translation = (item.get("translations") or {}).get("en") or {}
            description = (item.get("description") or translation.get("description") or "")
            description = strip_html(description)[:12000]
            posted_at = str(item.get("published_at") or item.get("created_at") or "")
            posted_at = posted_at.replace(" UTC", "+00:00")
            remote = bool(item.get("remote")) and not bool(item.get("hybrid"))
            jobs.append(Job("Recruitee", f"{token}:{item.get('id')}", title, company.name,
                            location or company.city or "Not specified", url, posted_at,
                            description, self._tags(item.get("department"),
                                                   item.get("employment_type_code"),
                                                   company.tags),
                            None, None, self._remote(location, description, remote)))
        return jobs


class AtsRegistry:
    def __init__(self, adapters=None, fetcher=fetch_json):
        self.adapters = adapters or [
            GreenhouseAdapter(fetcher), LeverAdapter(fetcher), AshbyAdapter(fetcher),
            WorkableAdapter(fetcher), SmartRecruitersAdapter(fetcher), RecruiteeAdapter(fetcher),
        ]

    def detect(self, url):
        for adapter in self.adapters:
            token = adapter.token_from_url(url or "")
            if token:
                return adapter, token
        return None, ""

    def adapter(self, name):
        return next((adapter for adapter in self.adapters if adapter.name == name), None)

    def fetch_company(self, company):
        adapter, token = None, ""
        if company.ats and company.ats_token:
            adapter = self.adapter(company.ats)
            token = company.ats_token
        if adapter is None:
            adapter, token = self.detect(company.careers_url or company.website)
        if adapter is None or not token:
            return []
        return adapter.fetch_jobs(company, token)
