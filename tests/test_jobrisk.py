from datetime import datetime, timezone

from jobagent.job import Job
from jobagent.jobrisk import assess_job
from jobagent.store import JobStore


def make_job(source="Greenhouse", posted="2026-01-01", seen="2026-01-02", description="x"):
    return Job(source, "1", "Software Engineer Intern", "Acme", "Bengaluru",
               "https://example.test/job", posted, description, ("intern",), 30000, None,
               False, "", seen)


def test_old_posting_is_high_risk():
    health = assess_job(make_job(posted="2024-01-01", seen="2024-01-02", description="short"))
    assert health["level"] == "high"
    assert health["liveness"] == "stale"
    assert any(signal["key"] == "age" for signal in health["signals"])


def test_fresh_detailed_posting_is_low_risk():
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    job = make_job(posted=now, seen=now,
                   description="Python FastAPI SQL Docker internship building REST APIs. " * 8)
    health = assess_job(job)
    assert health["level"] == "low"
    assert health["liveness"] == "fresh"


def test_manual_job_has_unverified_liveness():
    job = Job("Pasted", "abc", "Software Intern", "Acme", "India", "", "", "Python", ())
    health = assess_job(job)
    assert health["level"] == "unknown"
    assert health["liveness"] == "unknown"


def test_job_lifecycle_survives_upsert(tmp_path):
    store = JobStore(tmp_path / "lifecycle.sqlite3")
    first = Job("Greenhouse", "1", "Software Intern", "Acme", "India",
                "https://example.test/job", "2026-01-01", "Python", ("intern",))
    store.save_jobs([first])
    first_seen = store.find_job(first.key).first_seen_at
    assert first_seen

    second = Job("Greenhouse", "1", "Software Intern II", "Acme", "India",
                 "https://example.test/job", "2026-02-01", "Python and SQL", ("intern",))
    store.save_jobs([second])
    stored = store.find_job(first.key)
    assert stored.title == "Software Intern II"
    assert stored.first_seen_at == first_seen
    assert stored.last_seen_at >= first_seen
    assert stored.repost_count == 1
    assert stored.status == "open"
