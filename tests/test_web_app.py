from fastapi.testclient import TestClient

from jobagent.api import create_app
from jobagent.job import Job
from jobagent.outreach import contact_risk
from jobagent.store import JobStore

REMOTE = [{"description": "ignore"}, {
    "id": "1", "position": "Software Engineer Intern", "company": "Acme",
    "location": "Remote", "url": "https://remoteok.com/remote-jobs/swe-1",
    "date": "2026-12-01", "description": "Python, FastAPI, SQL and Docker internship.",
    "tags": ["python", "intern"], "salary_min": 30000,
}]
ARBEIT = {"data": []}


def fake_fetcher(url):
    return REMOTE if "remoteok" in url else ARBEIT


def test_static_shell_and_dashboard(tmp_path):
    client = TestClient(create_app(tmp_path / "app.sqlite3", fake_fetcher))
    page = client.get("/")
    assert page.status_code == 200
    assert "JobAgent" in page.text
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/styles.css").status_code == 200
    dashboard = client.get("/dashboard").json()
    assert dashboard["profile_name"]
    assert "stats" in dashboard and "ai" in dashboard and "smtp" in dashboard


def test_job_filters_detail_and_application_status(tmp_path):
    client = TestClient(create_app(tmp_path / "app.sqlite3", fake_fetcher))
    assert client.post("/refresh").json()["saved"] == 1
    result = client.get("/jobs", params={"role": "sde", "min_score": 0.2, "q": "acme"}).json()
    assert result["count"] == 1
    key = result["results"][0]["job"]["key"]
    detail = client.get("/jobs/detail", params={"key": key}).json()
    assert detail["job"]["company"] == "Acme"
    assert detail["score"]["score"] >= 0.2
    assert detail["score"]["overall"] >= 1
    assert len(detail["score"]["rubric"]) == 5
    assert detail["job"]["risk"]["level"] in {"low", "medium", "high", "unknown"}
    assert detail["job"]["first_seen_at"]
    prepared = client.post("/prepare", json={"job_key": key})
    assert prepared.status_code == 200
    applications = client.get("/applications").json()
    assert applications[0]["job"]["company"] == "Acme"
    updated = client.patch("/applications", json={"job_key": key, "status": "interview"})
    assert updated.json()["status"] == "interview"
    assert client.get("/applications").json()[0]["status"] == "interview"
    assert client.patch("/applications", json={"job_key": key, "status": "invalid"}).status_code == 400


def test_frontend_jobs_are_excluded_for_backend_profile(tmp_path):
    path = tmp_path / "app.sqlite3"
    store = JobStore(path)
    store.save_jobs([
        Job("Greenhouse", "f1", "SDE Intern - Frontend", "Frontend Co", "Bengaluru, India",
            "https://example.test/f1", "2026-12-01", "JavaScript, CSS, React", ("intern",), 30000, None, False),
        Job("Greenhouse", "b1", "Backend Engineer Intern", "Backend Co", "Bengaluru, India",
            "https://example.test/b1", "2026-12-01", "Java, Spring Boot, SQL", ("intern",), 30000, None, False),
    ])
    client = TestClient(create_app(path, fake_fetcher))
    result = client.get("/jobs", params={"role": "sde", "min_score": 0}).json()
    assert [item["job"]["company"] for item in result["results"]] == ["Backend Co"]
    assert result["results"][0]["fit"]["role_family"] == "backend"
    frontend = client.get("/jobs/detail", params={"key": "Greenhouse:f1"}).json()
    assert frontend["score"]["recommendation"] == "Skip"
    assert frontend["score"]["preference"] == "avoid"


def test_curated_targets_do_not_pollute_discovery(tmp_path):
    path = tmp_path / "app.sqlite3"
    store = JobStore(path)
    store.save_jobs([
        Job("Prospect", "p1", "Software Engineer Intern", "Prospect Co", "India",
            "https://example.test/p1", "", "Python", ("intern",), 80000, None, False),
        Job("Target", "t1", "Software Engineer Intern", "Target Co", "India",
            "https://example.test/t1", "", "Python", ("intern",), 80000, None, False),
        Job("Greenhouse", "g1", "Software Engineer Intern", "Live Co", "India",
            "https://example.test/g1", "2026-12-01", "Python and FastAPI", ("intern",), 30000, None, False),
    ])
    client = TestClient(create_app(path, fake_fetcher))
    result = client.get("/jobs", params={"role": "sde", "min_score": 0}).json()
    assert [item["job"]["source"] for item in result["results"]] == ["Greenhouse"]
    dashboard = client.get("/dashboard").json()
    assert dashboard["stats"]["jobs"] == 1


def test_jobs_are_scoped_to_india_onsite_or_remote(tmp_path):
    path = tmp_path / "app.sqlite3"
    store = JobStore(path)
    store.save_jobs([
        Job("Greenhouse", "in1", "Software Engineer Intern", "India Co", "Bengaluru, India",
            "https://example.test/in1", "2026-12-01", "Python", ("intern",), 30000, None, False),
        Job("Greenhouse", "us1", "Software Engineer Intern", "US Co", "Palo Alto, United States",
            "https://example.test/us1", "2026-12-01", "Python", ("intern",), 30000, None, False),
        Job("RemoteOK", "r1", "Software Engineer Intern", "Remote Co", "Berlin, Germany",
            "https://example.test/r1", "2026-12-01", "Python", ("intern",), 30000, None, True),
    ])
    client = TestClient(create_app(path, fake_fetcher))
    result = client.get("/jobs", params={"role": "sde", "min_score": 0}).json()
    assert {item["job"]["company"] for item in result["results"]} == {"India Co", "Remote Co"}
    onsite = client.get("/jobs", params={"role": "sde", "min_score": 0, "remote": "false"}).json()
    assert [item["job"]["company"] for item in onsite["results"]] == ["India Co"]
    assert client.get("/dashboard").json()["stats"]["jobs"] == 2


def test_interview_brief_works_offline(tmp_path, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    client = TestClient(create_app(tmp_path / "app.sqlite3", fake_fetcher))
    client.post("/refresh")
    key = client.get("/jobs", params={"role": "sde", "min_score": 0.2}).json()["results"][0]["job"]["key"]
    brief = client.post("/ai/interview", json={"job_key": key})
    assert brief.status_code == 200
    data = brief.json()
    assert data["mode"] == "grounded-offline"
    assert data["likely_questions"]
    assert data["star_stories"]


def test_profile_update_normalizes_and_rejects_oversized_payload(tmp_path):
    client = TestClient(create_app(tmp_path / "app.sqlite3", fake_fetcher))
    too_big = client.put("/profile", json={"name": "Ada", "padding": "x" * 200_000})
    assert too_big.status_code == 413
    updated = client.put("/profile", json={
        "name": "Ada Lovelace", "education": "B.Tech Computer Science",
        "skills": "Python, FastAPI",
    })
    assert updated.status_code == 200
    profile = updated.json()
    assert profile["education"]["degree"] == "B.Tech Computer Science"
    assert profile["skills"] == ["Python", "FastAPI"]
    assert profile["projects"] == []


def test_security_headers_are_applied(tmp_path):
    client = TestClient(create_app(tmp_path / "app.sqlite3", fake_fetcher))
    response = client.get("/")
    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert "default-src 'self'" in response.headers["content-security-policy"]
    assert response.headers["cache-control"] == "no-store"
    asset = client.get("/static/app.js")
    assert asset.status_code == 200
    assert "content-security-policy" in asset.headers


def test_registry_import_blocks_paths_outside_project(tmp_path):
    client = TestClient(create_app(tmp_path / "app.sqlite3", fake_fetcher))
    outside = tmp_path / "companies.json"
    outside.write_text("[]", encoding="utf-8")
    response = client.post("/registry/import", json={"path": str(outside)})
    assert response.status_code == 400
    assert "inside the project" in response.json()["detail"]


def test_contact_risk_distinguishes_recruiting_risks():
    assert contact_risk("Acme", "hr@acme.test")["level"] == "low"
    assert contact_risk("Comcast India", "talentaccommodations@comcast.com")["level"] == "high"
    assert contact_risk("Hisab", "support@hisab.co")["level"] == "high"
    mismatch = contact_risk("Gartner India", "careers@pendulum.com")
    assert mismatch["level"] == "medium"
    assert "domain" in mismatch["reasons"][0]
