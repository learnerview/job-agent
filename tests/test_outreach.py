import json

from fastapi.testclient import TestClient

from jobagent.api import create_app
from jobagent.company import Company
from jobagent.config import groq_enabled
from jobagent.job import Job
from jobagent.match import role_matches, score_job
from jobagent.outreach import (
    SmtpConfig,
    build_outreach,
    contact_for,
    create_drafts,
    extract_emails,
    filter_jobs,
    load_contacts,
    load_targets,
    role_family,
    send_outreach,
    target_jobs,
)
from jobagent.profile import Profile
from jobagent.prospects import build_prospects
from jobagent.store import JobStore


def sample_job(email_text=""):
    return Job("Target", "abc123", "Java Developer", "TVADARTHAM Technologies",
               "Surat, Gujarat, India", "https://example.test/job", "", 
               f"Java and Spring Boot. Contact {email_text}".strip(),
               ("Java", "Spring Boot"))


def test_extract_and_normalize_emails():
    emails = extract_emails("Mail HR@Acme.COM or jobs@acme.in. Ignore logo@x.png.")
    assert emails == ["hr@acme.com", "jobs@acme.in"]


def test_contacts_and_targets_are_available(tmp_path):
    contacts_path = tmp_path / "contacts.json"
    contacts_path.write_text(json.dumps({
        "Acme": {"email": "HR@Acme.test", "name": "HR Team"},
    }), encoding="utf-8")
    targets_path = tmp_path / "targets.json"
    targets_path.write_text(json.dumps({"targets": [{
        "company": "Acme", "title": "Java Developer Intern",
        "location": "Pune, India", "url": "https://acme.test/jobs/1",
        "tags": ["Java", "Spring Boot"],
        "description": "Java and Spring Boot internship.",
    }]}), encoding="utf-8")
    contacts = load_contacts(contacts_path)
    assert contacts["acme"]["email"] == "hr@acme.test"
    targets = load_targets(targets_path)
    jobs, target_map = target_jobs(targets)
    assert any("java" in job.title.lower() for job in jobs)
    java_job = next(job for job in jobs
                    if "java" in job.title.lower() and job.company == "Acme")
    assert target_map[java_job.key]["company"] == java_job.company
    assert contact_for(java_job, contacts, target_map[java_job.key])["email"]


def test_contact_falls_back_to_job_description():
    job = sample_job("hiring@acme.in")
    assert contact_for(job, {})["email"] == "hiring@acme.in"


def test_build_draft_and_store_roundtrip(tmp_path):
    profile = Profile.load()
    job = sample_job()
    scored = score_job(job, profile.skills())
    draft = build_outreach(profile, job, {"email": "hr@tvadartham.com", "name": "HR Team"}, scored)
    assert "TVADARTHAM" in draft["subject"]
    assert "SimplyDone4J" in draft["body"]
    store = JobStore(tmp_path / "outreach.sqlite3")
    outreach_id, created = store.save_outreach(draft)
    assert created and outreach_id
    entry = store.find_outreach(outreach_id)
    assert entry["contact_email"] == "hr@tvadartham.com"
    assert store.outreach_count("draft") == 1
    outreach_id_again, created_again = store.save_outreach(draft)
    assert outreach_id_again == outreach_id and not created_again
    store.mark_outreach_sent(outreach_id)
    assert store.outreach_count("sent") == 1


def test_dry_run_does_not_require_smtp():
    entry = {"contact_email": "hr@tvadartham.com", "reply_to": "me@example.com",
             "subject": "Application", "body": "Hello"}
    config = SmtpConfig(host="", sender="me@example.com", dry_run=True)
    result = send_outreach(entry, config=config, attachment_path=None)
    assert result["status"] == "dry-run"
    assert result["to"] == "hr@tvadartham.com"


def test_email_environment_aliases(monkeypatch):
    monkeypatch.setattr("jobagent.outreach.load_env_file", lambda: False)
    for name in ("SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASSWORD", "SMTP_FROM"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("EMAIL_USER", "person@gmail.com")
    monkeypatch.setenv("EMAIL_PASSWORD", "secret")
    config = SmtpConfig.from_env(dry_run=False)
    assert config.username == "person@gmail.com"
    assert config.password == "secret"
    assert config.host == "smtp.gmail.com"
    assert config.port == 587


def test_api_outreach_draft_and_dry_run(tmp_path, monkeypatch):
    db = tmp_path / "api.sqlite3"
    JobStore(db).save_jobs([Job(
        "RemoteOK", "1", "Java Developer Intern", "Acme", "Pune, India",
        "https://acme.test/jobs/1", "", "Java, Spring Boot, REST APIs and SQL.",
        ("Java", "Spring Boot"), 30000, None, False,
    )])
    monkeypatch.setattr("jobagent.api.load_contacts",
                        lambda: {"acme": {"email": "hr@acme.test", "name": "HR Team"}})
    client = TestClient(create_app(db))
    drafted = client.post("/outreach/draft",
                          json={"role": "java", "min_score": 0.0, "min_stipend": 0,
                                "from_jobs": True}).json()
    assert drafted["count"] >= 1
    assert all(item["contact_email"] for item in drafted["drafts"])
    first_id = drafted["drafts"][0]["id"]
    sent = client.post("/outreach/send",
                       json={"ids": [first_id], "send": False, "min_stipend": 0}).json()
    assert sent["results"][0]["status"] == "dry-run"
    assert client.get("/outreach").json()["drafts"] >= 1


def test_intern_matching_and_role_family():
    jobs = [
        Job("Target", "1", "Java Developer Intern", "Hisab", "Surat, India",
            "https://hisab.test/1", "", "Java, OOP and REST APIs.", ("Internship",)),
        Job("Target", "2", "Full Stack Intern", "Aquison Technologies", "Surat, India",
            "https://aquison.test/2", "", "React, Next.js and Node.js.", ("Internship",)),
        Job("Target", "3", "Software Developer Intern", "SocioLedger (Aanyor Technology)",
            "Surat, India", "https://socioledger.test/3", "", "Software development.", ("Internship",)),
        Job("Target", "4", "Software Trainee", "nopAccelerate", "Surat, India",
            "https://nop.test/4", "", "ASP.NET, C++ and JavaScript.", ("Internship",)),
        Job("Target", "5", "Intern", "IRIS Business Services", "Surat, India",
            "https://iris.test/5", "", "C# and .NET development.", ("Internship",)),
    ]
    interns = [job for job in jobs if role_matches(job, "intern")]
    companies = {job.company for job in interns}
    assert "Hisab" in companies
    assert "Aquison Technologies" in companies
    assert "SocioLedger (Aanyor Technology)" in companies
    assert "nopAccelerate" in companies
    assert role_family(jobs[1]) == "fullstack"
    assert role_family(jobs[4]) == "dotnet"


def test_candidate_composed_email_is_profile_driven():
    profile = Profile.load()
    job = sample_job()
    body = build_outreach(profile, job, {"email": "hello@acme.test"})["body"]
    assert body.startswith("Respected Hiring Team,")
    assert profile.field("name") in body
    assert "SimplyDone4J" in body
    assert "JobAgent" in body
    assert "depth over breadth" in body
    assert "ALso" not in body
    assert "SPring" not in body
    assert "anytech" not in body
    assert "breath" not in body
    assert "refernces" not in body
    assert f"Phone: {profile.field('phone')}" in body
    for label, key in (("GitHub", "github"), ("LinkedIn", "linkedin"), ("LeetCode", "leetcode")):
        assert f"{label}: {profile.link(key)}" in body


def test_stipend_filter_skips_low_and_unknown_and_uses_benchmarks(tmp_path):
    profile = Profile.load()
    store = JobStore(tmp_path / "stipend.sqlite3")
    contacts = {
        "acme high": {"email": "hr@acme.test"},
        "acme low": {"email": "hr@acme-low.test"},
        "acme unknown": {"email": "hr@acme-unknown.test"},
        "microsoft india": {"email": "hr@microsoft.test"},
    }
    jobs = [
        Job("Test", "high", "Software Intern", "Acme High", "Bengaluru",
            "https://acme.test/high", "", "Java and Spring Boot", salary_min=30000),
        Job("Test", "low", "Software Intern", "Acme Low", "Bengaluru",
            "https://acme.test/low", "", "Java and Spring Boot", salary_min=10000),
        Job("Test", "unknown", "Software Intern", "Acme Unknown", "Bengaluru",
            "https://acme.test/unknown", "", "Java and Spring Boot"),
        Job("Test", "bench", "Software Intern", "Microsoft India", "Hyderabad",
            "https://acme.test/bench", "", "Java and Spring Boot"),
    ]
    result = create_drafts(profile, store, jobs, contacts=contacts, min_stipend=25000,
                           benchmarks={"microsoft-india": 80000})
    assert {draft["company"] for draft in result["drafts"]} == {"Acme High", "Microsoft India"}
    reasons = {skip["company"]: skip["reason"] for skip in result["skipped"]}
    assert reasons["Acme Low"] == "stipend below threshold"
    assert reasons["Acme Unknown"] == "stipend unknown or below threshold"


def test_tech_intern_filter_excludes_non_tech_roles():
    software = Job("Test", "1", "Software Engineer Intern", "Acme", "Bengaluru", "", "", "")
    law = Job("Test", "2", "Legal Intern", "Acme", "Bengaluru", "", "", "")
    marketing = Job("Test", "3", "AI Marketing Internship", "Acme", "Zurich", "", "", "")
    data = Job("Test", "4", "Data Analytics Intern", "Acme", "Austin", "", "", "")
    security = Job("Test", "5", "Security Consultant Intern", "Acme", "Bengaluru", "", "", "")
    finance = Job("Test", "6", "Trainee - Finance", "Acme", "Bengaluru", "", "", "")
    audit = Job("Test", "7", "IT Audit Intern", "Acme", "Bengaluru", "", "", "")
    assert role_matches(software, "sde")
    assert role_matches(data, "sde")
    assert role_matches(security, "sde")
    assert not role_matches(law, "sde")
    assert not role_matches(marketing, "sde")
    assert not role_matches(finance, "sde")
    assert not role_matches(audit, "sde")


def test_filter_jobs_allows_remote_outside_india_and_india_code():
    india = Job("Test", "1", "Software Engineer Intern", "Acme", "Chennai, in", "", "", "")
    remote = Job("Test", "2", "Software Engineer Intern", "Acme", "Berlin", "", "", "", remote=True)
    onsite_abroad = Job("Test", "3", "Software Engineer Intern", "Acme", "Berlin", "", "", "")
    hybrid_abroad = Job("Test", "4", "Software Engineer Intern", "Acme",
                        "Hybrid - San Francisco, CA", "", "", "", remote=True)
    city_only = Job("Test", "5", "Software Engineer Intern", "Acme", "Pune", "", "", "")
    selected = filter_jobs([india, remote, onsite_abroad, hybrid_abroad, city_only], "India",
                           allow_remote_elsewhere=True)
    assert [job.key for job in selected] == ["Test:1", "Test:2", "Test:5"]


def test_build_prospects_only_uses_hr_contacts_and_high_benchmarks():
    companies = [Company("Freshworks", city="Bengaluru"), Company("Unknown Co")]
    contacts = {
        "freshworks": {"email": "careers@freshworks.com", "type": "hr"},
        "unknown co": {"email": "info@unknown.test", "type": "general"},
    }
    jobs = build_prospects(companies, contacts=contacts,
                           benchmarks={"freshworks": 30000}, min_stipend=25000)
    assert [job.company for job in jobs] == ["Freshworks"]
    assert jobs[0].title == "Software Engineer Intern"


def test_groq_is_opt_in(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.delenv("JOBAGENT_USE_GROQ", raising=False)
    assert not groq_enabled()
    monkeypatch.setenv("JOBAGENT_USE_GROQ", "true")
    assert groq_enabled()
