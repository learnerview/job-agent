import re

from .jobtime import age_days
from .stipend import job_stipend

UNVERIFIED_SOURCES = {"Pasted", "Target", "Prospect"}
EVERGREEN = re.compile(
    r"(evergreen|always hiring|talent pool|future opportunities|general application|"
    r"open application|multiple positions)", re.IGNORECASE)


def _signal(key, label, detail, severity, points):
    return {"key": key, "label": label, "detail": detail, "severity": severity, "points": points}


def assess_job(job, now=None):
    posted_days = age_days(job.posted_at, now)
    seen_days = age_days(job.last_seen_at, now)
    freshness = {
        "posted_days": round(posted_days, 1) if posted_days is not None else None,
        "seen_days": round(seen_days, 1) if seen_days is not None else None,
    }
    if job.source in UNVERIFIED_SOURCES:
        return {
            "level": "unknown",
            "score": 0,
            "liveness": "unknown",
            "signals": [],
            "reasons": ["Manual or curated job; posting liveness was not verified"],
            "freshness": freshness,
            "summary": "Liveness not verified for this manual job.",
        }

    signals = []

    def add(key, label, detail, severity, points):
        signals.append(_signal(key, label, detail, severity, points))

    if job.status == "closed":
        add("closed", "Closed posting", "This posting is marked closed.", "high", 40)
    if posted_days is not None:
        if posted_days > 90:
            add("age", "Old posting", f"Posted {round(posted_days)} days ago.", "high", 28)
        elif posted_days > 60:
            add("age", "Aging posting", f"Posted {round(posted_days)} days ago.", "medium", 18)
        elif posted_days > 30:
            add("age", "Older posting", f"Posted {round(posted_days)} days ago.", "medium", 10)
    else:
        add("missing_date", "No posting date", "The source did not provide a posting date.", "low", 5)

    if seen_days is not None:
        if seen_days > 60:
            add("unseen", "Not seen recently", f"Last observed {round(seen_days)} days ago.", "high", 22)
        elif seen_days > 30:
            add("unseen", "May be stale", f"Last observed {round(seen_days)} days ago.", "medium", 14)
        elif seen_days > 14:
            add("unseen", "Needs recheck", f"Last observed {round(seen_days)} days ago.", "low", 5)

    description = str(job.description or "")
    if not description.strip():
        add("no_description", "No description", "No role description was saved.", "high", 15)
    elif len(description) < 200:
        add("thin_description", "Thin description", "The description is unusually short.", "medium", 12)
    elif len(description) < 500:
        add("short_description", "Short description", "The description has limited role detail.", "low", 5)

    if not str(job.url or "").strip():
        add("no_url", "No apply link", "No public posting URL is attached.", "medium", 10)
    if job.repost_count >= 3:
        add("reposts", "Repeated reposts", f"Seen with {job.repost_count} date changes.", "medium", 10)
    elif job.repost_count > 0:
        add("reposts", "Reposted", f"Posting date changed {job.repost_count} time(s).", "low", 4)
    if job_stipend(job) is None:
        add("no_stipend", "Stipend not stated", "Compensation is not explicit in the posting.", "low", 6)
    if not str(job.location or "").strip() or job.location.lower() in {"unknown", "not specified"}:
        add("no_location", "Location unclear", "The posting does not state a usable location.", "low", 4)
    if str(job.company or "").strip().lower() in {"", "unknown", "provided by candidate"}:
        add("no_company", "Company unclear", "The company name is missing or generic.", "medium", 8)
    if EVERGREEN.search(f"{job.title} {description}"):
        add("evergreen", "Evergreen language", "The posting contains talent-pool or always-hiring language.",
            "medium", 8)

    total = min(100, sum(item["points"] for item in signals))
    if total >= 35:
        level = "high"
    elif total >= 14:
        level = "medium"
    else:
        level = "low"

    if job.status == "closed":
        liveness = "closed"
    elif seen_days is None:
        liveness = "unknown"
    elif seen_days > 30:
        liveness = "stale"
    elif seen_days > 14:
        liveness = "aging"
    else:
        liveness = "fresh"

    reasons = [item["label"] for item in signals]
    if reasons:
        summary = f"{level.title()} risk: " + ", ".join(reasons[:4])
    else:
        summary = "No stale or ghost signals detected."
    return {
        "level": level,
        "score": total,
        "liveness": liveness,
        "signals": signals,
        "reasons": reasons,
        "freshness": freshness,
        "summary": summary,
    }
