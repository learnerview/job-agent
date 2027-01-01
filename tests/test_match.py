from datetime import datetime, timezone

from jobagent.job import Job
from jobagent.match import canonical_skill, rank_jobs, role_matches, score_job
from jobagent.profile import Profile

NOW = datetime(2026, 12, 2, tzinfo=timezone.utc)


def test_canonical_skill_ignores_trailing_version():
    assert canonical_skill("Java 21") == "java"
    assert canonical_skill("Python 3.11") == "python"
    assert canonical_skill("Spring Boot 3") == "spring"


def job(title, description, tags=()):
    return Job("RemoteOK", title, title, "Acme", "Remote", "https://remoteok.com/j/1",
               "2026-11-29", description, tags)


def test_tech_intern_title_with_team_suffix_is_recognized():
    amazon = job("Software Development Engineer Intern – May 2027 (2 month), Amazon University Talent Acquisition",
                 "Java, Python, SQL and cloud systems.")
    assert role_matches(amazon, "sde")
    hr = job("Talent Acquisition Intern", "Recruiting and human resources.")
    assert not role_matches(hr, "sde")


def test_role_and_fit():
    sample = job("AI Engineer", "Python, PyTorch, RAG and FastAPI.", ("ai",))
    assert role_matches(sample, "ai")
    assert not role_matches(sample, "designer")
    scored = score_job(sample, ["python", "pytorch"], now=NOW)
    assert scored["score"] >= 0.4
    assert scored["overall"] >= 2.5
    assert "rag" in scored["missing"]
    assert len(scored["rubric"]) == 5
    assert scored["recommendation"] in {"Consider", "Research first", "Skip"}


def test_freshness_uses_injected_time():
    sample = job("AI Engineer Intern", "Python and PyTorch.", ("ai",))
    fresh = score_job(sample, ["python", "pytorch"], now=NOW)
    stale = score_job(sample, ["python", "pytorch"],
                      now=datetime(2027, 6, 1, tzinfo=timezone.utc))
    assert fresh["overall"] > stale["overall"]
    assert next(item for item in stale["rubric"] if item["key"] == "freshness")["score"] == 1.0


def test_profile_evidence_changes_the_rubric():
    profile = Profile.load()
    sample = job("Software Engineer Intern", "Python, FastAPI, SQL and Docker required.", ("intern",))
    scored = score_job(sample, profile.skills(), profile=profile, now=NOW)
    assert scored["overall"] >= 4.0
    assert scored["recommendation"] == "Apply"
    assert scored["covered"] == ["python", "fastapi", "sql", "docker"]
    evidence = {item["skill"]: item["status"] for item in scored["evidence"]}
    assert evidence["python"] == "demonstrated"
    assert evidence["fastapi"] == "demonstrated"


def test_non_internship_is_capped_for_sde_scope():
    profile = Profile.load()
    sample = job("Java Developer", "Java, Spring Boot, REST APIs and SQL.", ("Java",))
    scored = score_job(sample, profile.skills(), profile=profile, role="sde", now=NOW)
    assert scored["overall"] <= 3.0
    assert scored["recommendation"] == "Research first"


def test_rank_filters_low_fit():
    jobs = [job("AI Engineer Intern", "Python PyTorch RAG"), job("Backend", "Java Spring")]
    ranked = rank_jobs(jobs, "ai", ["python", "pytorch"], 0.4, 10)
    assert len(ranked) == 1 and ranked[0]["job"].title == "AI Engineer Intern"


def test_frontend_is_skipped_for_backend_profile():
    profile = Profile.load()
    frontend = job("SDE Intern - Frontend", "JavaScript, CSS, React and Docker.", ("intern",))
    backend = job("Backend Engineer Intern", "Java, Spring Boot, SQL and Docker.", ("intern",))
    skipped = score_job(frontend, profile.skills(), profile=profile, role="sde", now=NOW)
    assert skipped["role_family"] == "frontend"
    assert skipped["recommendation"] == "Skip"
    assert skipped["overall"] <= 2.4
    matched = score_job(backend, profile.skills(), profile=profile, role="sde", now=NOW)
    assert matched["role_family"] == "backend"
    assert matched["recommendation"] == "Apply"
    assert matched["overall"] > skipped["overall"]
    ranked = rank_jobs([frontend, backend], "sde", profile.skills(), 0.0, 10, profile=profile, now=NOW)
    assert [item["job"].title for item in ranked] == ["Backend Engineer Intern"]


def test_adjacent_security_role_is_capped():
    profile = Profile.load()
    security = job("Security Consultant Intern", "Networking, Linux and security.", ("intern",))
    scored = score_job(security, profile.skills(), profile=profile, role="sde", now=NOW)
    assert scored["role_family"] == "security"
    assert scored["preference"] == "outside"
    assert scored["recommendation"] == "Research first"
    assert scored["overall"] <= 3.2
