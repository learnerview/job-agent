import hashlib
import json
import os
import re
import smtplib
import ssl
from dataclasses import dataclass, field
from email.message import EmailMessage
from email.utils import formataddr
from pathlib import Path

from .config import (
    CONTACTS_PATH,
    ENV_PATH,
    MIN_MONTHLY_STIPEND,
    RESUME_PDF_PATH,
    SMTP_TIMEOUT_SECONDS,
    TARGETS_PATH,
)
from .job import Job
from .match import score_job
from .stipend import load_benchmarks, meets_stipend

EMAIL_RE = re.compile(
    r"(?<![\w.+-])([A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,})(?![A-Z0-9_-])",
    re.IGNORECASE,
)
BLOCKED_EMAIL_DOMAINS = {"example.com", "example.org", "example.net", "localhost"}
SMTP_DEFAULTS = {
    "gmail.com": ("smtp.gmail.com", 587),
    "googlemail.com": ("smtp.gmail.com", 587),
    "outlook.com": ("smtp.office365.com", 587),
    "hotmail.com": ("smtp.office365.com", 587),
    "live.com": ("smtp.office365.com", 587),
    "yahoo.com": ("smtp.mail.yahoo.com", 587),
    "icloud.com": ("smtp.mail.me.com", 587),
    "zoho.com": ("smtp.zoho.com", 587),
}


class OutreachError(RuntimeError):
    pass


@dataclass(frozen=True)
class SmtpConfig:
    host: str
    port: int = 587
    username: str = ""
    password: str = field(default="", repr=False)
    sender: str = ""
    sender_name: str = ""
    use_tls: bool = True
    use_ssl: bool = False
    dry_run: bool = True

    @property
    def from_address(self):
        return self.sender or self.username

    @property
    def configured(self):
        return bool(self.host and self.from_address)

    @classmethod
    def from_env(cls, dry_run=True):
        load_env_file()
        host = (os.getenv("SMTP_HOST") or os.getenv("EMAIL_HOST") or "").strip()
        raw_port = (os.getenv("SMTP_PORT") or os.getenv("EMAIL_PORT") or "").strip()
        username = (os.getenv("SMTP_USER") or os.getenv("EMAIL_USER") or "").strip()
        password = os.getenv("SMTP_PASSWORD") or os.getenv("EMAIL_PASSWORD") or ""
        sender = (os.getenv("SMTP_FROM") or os.getenv("EMAIL_FROM") or username).strip()
        sender_name = (os.getenv("SMTP_FROM_NAME") or os.getenv("EMAIL_FROM_NAME") or "").strip()
        use_tls = (os.getenv("SMTP_TLS") or "true").strip().lower() not in {"0", "false", "no", "off"}
        use_ssl = (os.getenv("SMTP_SSL") or "false").strip().lower() in {"1", "true", "yes", "on"}
        default_port = 465 if use_ssl else 587
        if not host and "@" in username:
            domain = username.rsplit("@", 1)[-1].lower()
            host, default_port = SMTP_DEFAULTS.get(domain, (host, default_port))
        port = int(raw_port or default_port)
        return cls(host=host, port=port, username=username, password=password,
                   sender=sender, sender_name=sender_name, use_tls=use_tls,
                   use_ssl=use_ssl, dry_run=dry_run)


def load_env_file(path=ENV_PATH):
    path = Path(path)
    if not path.exists():
        return False
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value
    return True


def normalize_email(value):
    email = str(value or "").strip().strip(".,;:()<>[]").lower()
    if not EMAIL_RE.fullmatch(email):
        return ""
    domain = email.rsplit("@", 1)[-1]
    if domain in BLOCKED_EMAIL_DOMAINS or domain.endswith((".png", ".jpg", ".jpeg", ".gif", ".webp")):
        return ""
    return email


def extract_emails(text):
    found = []
    for match in EMAIL_RE.finditer(text or ""):
        email = normalize_email(match.group(1))
        if email and email not in found:
            found.append(email)
    return found


RISKY_LOCAL = re.compile(
    r"^(privacy|legal|abuse|security|securityteam|noreply|no-reply|webmaster|postmaster|"
    r"unsubscribe|billing|accounts|support|helpdesk|sales|marketing|press|media|spam|"
    r"grievance|dpo|compliance)$",
    re.IGNORECASE,
)
ACCESSIBILITY_LOCAL = re.compile(r"(accommodation|accessibility|disability)", re.IGNORECASE)
COMPANY_NOISE = {
    "india", "indian", "global", "international", "technologies", "technology", "tech",
    "solutions", "services", "software", "systems", "labs", "group", "company", "corp",
    "corporation", "limited", "ltd", "inc", "pvt", "private", "the",
}


def contact_risk(company, email):
    """Flag public inboxes that are unlikely to reach a recruiter or look mismatched."""
    normalized = normalize_email(email)
    if not normalized:
        return {"level": "high", "reasons": ["invalid contact email"]}
    local, domain = normalized.split("@", 1)
    reasons = []
    level = "low"
    if ACCESSIBILITY_LOCAL.search(local):
        level = "high"
        reasons.append("accessibility/HR accommodation inbox, not a recruiting inbox")
    elif RISKY_LOCAL.fullmatch(local):
        level = "high"
        reasons.append("role inbox is unrelated to recruiting")
    company_tokens = {token for token in re.findall(r"[a-z0-9]+", (company or "").lower())
                      if len(token) > 2 and token not in COMPANY_NOISE}
    domain_tokens = {token for token in re.findall(r"[a-z0-9]+", domain.rsplit(".", 1)[0].lower())
                     if len(token) > 2 and token not in COMPANY_NOISE}
    if company_tokens and domain_tokens and not any(
            token in candidate or candidate in token
            for token in company_tokens for candidate in domain_tokens):
        if level != "high":
            level = "medium"
        reasons.append("email domain does not clearly match the company; verify the legal entity or subsidiary")
    return {"level": level, "reasons": reasons}


def load_contacts(path=CONTACTS_PATH):
    path = Path(path)
    if not path.exists():
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    raw = payload.get("contacts", payload)
    contacts = {}
    for company, value in raw.items():
        if isinstance(value, str):
            value = {"email": value}
        if not isinstance(value, dict):
            continue
        email = normalize_email(value.get("email"))
        if not email:
            continue
        entry = dict(value)
        entry["email"] = email
        contacts[company.strip().lower()] = entry
    return contacts


def load_targets(path=TARGETS_PATH):
    path = Path(path)
    if not path.exists():
        return []
    payload = json.loads(path.read_text(encoding="utf-8"))
    targets = payload.get("targets", payload)
    return [target for target in targets if isinstance(target, dict) and target.get("company")
            and target.get("title")]


def target_job(target):
    company = str(target.get("company", "")).strip()
    title = str(target.get("title", "")).strip()
    url = str(target.get("url", "")).strip()
    digest = hashlib.sha1(f"{company}|{title}|{url}".encode("utf-8")).hexdigest()[:12]
    return Job(
        source="Target",
        external_id=digest,
        title=title,
        company=company,
        location=str(target.get("location", "Surat, Gujarat, India")).strip(),
        url=url,
        posted_at=str(target.get("posted_at", "")).strip(),
        description=str(target.get("description", "")).strip()[:12000],
        tags=tuple(str(tag) for tag in target.get("tags", [])),
        salary_min=target.get("salary_min"),
        salary_max=target.get("salary_max"),
        remote=bool(target.get("remote", False)),
    )


def target_jobs(targets):
    jobs = [target_job(target) for target in targets]
    return jobs, {job.key: target for job, target in zip(jobs, targets)}


INDIA_LOCATION_TERMS = (
    "india", "bengaluru", "bangalore", "mumbai", "new delhi", "delhi", "hyderabad",
    "pune", "chennai", "gurugram", "gurgaon", "noida", "kolkata", "ahmedabad",
    "vadodara", "jaipur", "chandigarh", "indore", "coimbatore", "kochi",
    "thiruvananthapuram", "trivandrum", "visakhapatnam", "bhubaneswar", "nagpur",
    "lucknow", "mysuru", "mysore", "surat", "rajkot", "gandhinagar", "dehradun",
    "karnataka", "maharashtra", "telangana", "tamil nadu", "haryana", "uttar pradesh",
    "gujarat", "kerala", "rajasthan", "west bengal", "madhya pradesh", "punjab",
    "odisha", "andhra pradesh",
)


def _location_matches(job, location):
    wanted = (location or "").lower().strip()
    actual = (job.location or "").lower()
    if not wanted:
        return True
    if wanted in actual:
        return True
    if wanted == "india":
        if re.search(r"(?:^|,\s*)(?:in|india)\s*$", actual):
            return True
        return any(_mentions(term, actual) for term in INDIA_LOCATION_TERMS)
    return False


def filter_jobs(jobs, location="", onsite_only=False, allow_remote_elsewhere=False):
    selected = []
    for job in jobs:
        if onsite_only and job.remote:
            continue
        remote_elsewhere = (allow_remote_elsewhere and job.remote
                            and "hybrid" not in (job.location or "").lower())
        if not _location_matches(job, location) and not remote_elsewhere:
            continue
        selected.append(job)
    return selected


def contact_for(job, contacts=None, target=None):
    if target:
        email = normalize_email(target.get("contact_email"))
        if email:
            return {"email": email, "name": target.get("contact_name") or "Hiring Team",
                    "source": target.get("url", ""), "notes": target.get("notes", "")}
    contacts = contacts if contacts is not None else load_contacts()
    key = (job.company or "").strip().lower()
    if key in contacts:
        entry = dict(contacts[key])
        return {"email": entry["email"], "name": entry.get("name") or "Hiring Team",
                "source": entry.get("source", ""), "notes": entry.get("notes", "")}
    for email in extract_emails(job.description):
        return {"email": email, "name": "Hiring Team", "source": job.url,
                "notes": "Extracted from the public job description."}
    return None


def email_subject(profile, job):
    name = (profile.field("name") or "Candidate").title()
    return f"Application for {job.title} at {job.company} - {name}"


def _mentions(term, text):
    return bool(re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", text))


def role_family(job):
    text = " ".join([job.title, " ".join(job.tags), job.description]).lower()
    if any(_mentions(term, text) for term in ("java", "spring", "hibernate", "maven", "junit")):
        return "java"
    if any(_mentions(term, text) for term in ("c#", ".net", "asp.net", "dotnet")):
        return "dotnet"
    if any(_mentions(term, text) for term in ("full stack", "fullstack", "react", "next.js",
                                               "node", "frontend", "android", "shopify", "salesforce")):
        return "fullstack"
    if any(_mentions(term, text) for term in ("python", "fastapi", "django", "flask", "pytorch",
                                               "machine learning", "data science", "llm", "rag")):
        return "python"
    return "software"


def _project_bullets(profile, name):
    for project in profile.field("projects", []):
        if name.lower() in str(project.get("name", "")).lower():
            return [str(bullet) for bullet in project.get("bullets", [])]
    return []


def _project_block(profile, name, intro, max_bullets=3):
    bullets = _project_bullets(profile, name)[:max_bullets]
    if not bullets:
        return intro
    return intro.rstrip() + "\n" + "\n".join(f"- {bullet}" for bullet in bullets)


def _body_paragraphs(profile, job, family):
    if family == "java":
        return [
            _project_block(profile, "SimplyDone4J",
                           "My strongest Java work is SimplyDone4J, a Spring Boot library published to Maven Central:"),
            _project_block(profile, "ARARE",
                           "I also developed the solver module for ARARE, a university timetable scheduling system:"),
        ]
    if family == "fullstack":
        return [
            _project_block(profile, "JobAgent",
                           "My strongest full-stack work is JobAgent, built with Python, FastAPI, SQLite, "
                           "REST APIs, HTML, CSS and JavaScript:"),
            _project_block(profile, "SimplyDone4J",
                           "I also built SimplyDone4J, a Java/Spring Boot library for reliable background processing:"),
        ]
    if family == "python":
        return [
            _project_block(profile, "JobAgent",
                           "My strongest Python work is JobAgent, an end-to-end FastAPI application with SQLite "
                           "persistence, REST APIs, NumPy-based retrieval, automated tests and Docker:"),
            _project_block(profile, "SimplyDone4J",
                           "I also built SimplyDone4J, a Java/Spring Boot library for reliable Redis-backed processing:"),
        ]
    if family == "dotnet":
        return [
            _project_block(profile, "SimplyDone4J",
                           "My core stack is Java and Python, but I have strong OOP, SQL and data-structures "
                           "fundamentals. In SimplyDone4J:"),
            _project_block(profile, "JobAgent",
                           "In JobAgent I built an end-to-end FastAPI and SQLite application with REST APIs and "
                           "automated tests:"),
            "I am comfortable ramping up quickly on C#/.NET and the team's stack.",
        ]
    return [
        _project_block(profile, "SimplyDone4J",
                       "I have built end-to-end software in both Java and Python. In SimplyDone4J:"),
        _project_block(profile, "JobAgent",
                       "In JobAgent I built a FastAPI and SQLite application with REST APIs, a browser UI and "
                       "automated tests:"),
    ]


def email_contact_block(profile):
    lines = []
    phone = str(profile.field("phone") or "").strip()
    email = str(profile.field("email") or "").strip()
    links = profile.field("links", {}) or {}
    if phone:
        lines.append(f"Phone: {phone}")
    if email:
        lines.append(f"Email: {email}")
    for label, key in (("GitHub", "github"), ("LinkedIn", "linkedin"),
                       ("LeetCode", "leetcode"), ("Codeforces", "codeforces"),
                       ("CodeChef", "codechef")):
        url = str(links.get(key) or "").strip()
        if url:
            lines.append(f"{label}: {url}")
    return "\n".join(lines)


def email_body(profile, job, scored, contact_name="Hiring Team"):
    name = str(profile.field("name") or "Candidate").strip()
    education = profile.field("education", {}) or {}
    degree = str(education.get("degree") or "").strip()
    college = str(education.get("college") or "").strip()
    greeting = str(contact_name or "Hiring Team").strip()
    coverage = ", ".join(list((scored or {}).get("covered", []))[:6])
    intro = f"I am {name}."
    if degree:
        intro += f" I am pursuing {degree}" + (f" at {college}." if college else ".")
    intro += f" I am applying for the {job.title} role at {job.company}."
    if coverage:
        intro += f" My relevant skills include {coverage}."
    paragraphs = [
        f"Respected {greeting},",
        intro,
        _project_block(profile, "SimplyDone4J",
                       "My strongest Java work is SimplyDone4J, a library for reliable "
                       "background job processing:"),
        _project_block(profile, "JobAgent",
                       "In JobAgent I built an end-to-end FastAPI and SQLite application with "
                       "REST APIs, a browser UI and automated tests:"),
        "I enjoy learning new stacks quickly and focusing on depth over breadth, so I can "
        "contribute across the team's tooling and adapt to unfamiliar problems.",
        "I have attached my resume for your reference. Thank you for your time and consideration.",
        f"Sincerely,\n{name}",
    ]
    body = "\n\n".join(part.strip() for part in paragraphs if part.strip())
    contact_block = email_contact_block(profile)
    return body + ("\n\n" + contact_block if contact_block else "")


def build_outreach(profile, job, contact, scored=None):
    scored = scored or score_job(job, profile.skills(), profile=profile)
    return {
        "job_key": job.key,
        "company": job.company,
        "job_title": job.title,
        "job_url": job.url,
        "contact_email": normalize_email(contact.get("email")),
        "contact_name": contact.get("name") or "Hiring Team",
        "contact_source": contact.get("source", ""),
        "contact_notes": contact.get("notes", ""),
        "subject": email_subject(profile, job),
        "body": email_body(profile, job, scored, contact.get("name") or "Hiring Team"),
        "reply_to": profile.field("email"),
    }


def create_drafts(profile, store, jobs, contacts=None, targets=None, contact_override="",
                  min_stipend=MIN_MONTHLY_STIPEND, benchmarks=None):
    contacts = contacts if contacts is not None else load_contacts()
    targets = targets or {}
    benchmarks = benchmarks if benchmarks is not None else (load_benchmarks() if min_stipend > 0 else {})
    if contact_override and len(jobs) != 1:
        raise ValueError("A contact override requires exactly one job")
    drafts, skipped = [], []
    for job in jobs:
        if store.company_already_contacted(job.company):
            skipped.append({"job_key": job.key, "company": job.company,
                            "title": job.title, "reason": "company already contacted"})
            continue
        stipend = meets_stipend(job, min_stipend, benchmarks)
        if not stipend["eligible"]:
            reason = ("stipend below threshold" if stipend["monthly"] is not None
                      else "stipend unknown or below threshold")
            skipped.append({"job_key": job.key, "company": job.company,
                            "title": job.title, "reason": reason, "stipend": stipend})
            continue
        target = targets.get(job.key)
        contact = None
        if contact_override:
            contact = {"email": normalize_email(contact_override), "name": "Hiring Team",
                       "source": "manual override", "notes": ""}
        else:
            contact = contact_for(job, contacts, target)
        if not contact or not contact.get("email"):
            skipped.append({"job_key": job.key, "company": job.company,
                            "title": job.title, "reason": "no public contact email"})
            continue
        draft = build_outreach(profile, job, contact)
        outreach_id, created = store.save_outreach(draft)
        saved = store.find_outreach(outreach_id)
        drafts.append({**draft, "id": outreach_id, "created": created,
                       "status": saved["status"] if saved else "draft"})
    return {"drafts": drafts, "skipped": skipped}


def send_outreach(entry, config=None, attachment_path=RESUME_PDF_PATH, smtp_factory=None):
    config = config or SmtpConfig.from_env()
    to_address = normalize_email(entry.get("contact_email"))
    if not to_address:
        raise OutreachError("Draft has no valid contact email")
    from_address = normalize_email(config.from_address) or normalize_email(entry.get("reply_to"))
    if not from_address and not config.dry_run:
        raise OutreachError("SMTP_FROM or SMTP_USER is required")
    from_address = from_address or "preview@dry-run.invalid"
    message = EmailMessage()
    message["From"] = formataddr((config.sender_name, from_address)) if config.sender_name else from_address
    message["To"] = to_address
    message["Reply-To"] = normalize_email(entry.get("reply_to")) or from_address
    message["Subject"] = entry.get("subject") or "Internship application"
    message.set_content(entry.get("body") or "")
    attachment = Path(attachment_path) if attachment_path else None
    if attachment and attachment.exists():
        message.add_attachment(attachment.read_bytes(), maintype="application",
                               subtype="pdf", filename=attachment.name)
    result = {"to": to_address, "subject": message["Subject"],
              "attachment": str(attachment) if attachment and attachment.exists() else ""}
    if config.dry_run:
        result["status"] = "dry-run"
        return result
    if not config.configured:
        raise OutreachError("SMTP is not configured")
    factory = smtp_factory or (smtplib.SMTP_SSL if config.use_ssl else smtplib.SMTP)
    try:
        with factory(config.host, config.port, timeout=SMTP_TIMEOUT_SECONDS) as smtp:
            smtp.ehlo()
            if config.use_tls and not config.use_ssl:
                smtp.starttls(context=ssl.create_default_context())
                smtp.ehlo()
            if config.username:
                smtp.login(config.username, config.password)
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        raise OutreachError(f"SMTP send failed: {exc}") from exc
    result["status"] = "sent"
    return result


def smtp_status():
    load_env_file()
    config = SmtpConfig.from_env()
    return {
        "configured": config.configured,
        "host": config.host,
        "port": config.port,
        "sender": config.from_address,
        "use_tls": config.use_tls,
        "use_ssl": config.use_ssl,
        "dry_run_default": True,
    }
