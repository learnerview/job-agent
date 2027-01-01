from fastapi.testclient import TestClient

from jobagent.api import create_app
from jobagent.profile import Profile

REMOTE = [{"description": "ignore"}, {
    "id": "1", "position": "ML Engineer", "company": "Acme", "location": "Remote",
    "url": "https://remoteok.com/remote-jobs/ml-1", "date": "2026-11-29",
    "description": "Python, PyTorch, RAG and FastAPI.", "tags": ["python"], "salary_min": 1000,
}]
ARBEIT = {"data": [{
    "slug": "ml-2", "title": "AI Engineer", "company_name": "Beta", "location": "Berlin",
    "url": "https://www.arbeitnow.com/jobs/ml-2", "created_at": "1796000000",
    "description": "Scikit-learn, SQL and Docker.", "tags": ["Remote"], "remote": True,
}]}


def fake_fetcher(url):
    return REMOTE if "remoteok" in url else ARBEIT


client = TestClient(create_app("jobagent/tests/test_agent.sqlite3", fake_fetcher))


def test_pages_and_profile():
    assert "JobAgent" in client.get("/").text
    assert "Application Form Demo" in client.get("/demo").text
    assert client.get("/health").status_code == 200
    assert client.get("/profile").json()["name"] == Profile.load().field("name")


def test_full_flow():
    assert client.post("/refresh").json()["saved"] == 2
    result = client.get("/jobs?role=ai&min_score=0.3").json()
    assert result["count"] >= 1
    assert result["results"][0]["fit"]["rubric"]
    assert result["results"][0]["job"]["risk"]["level"] in {"low", "medium", "high", "unknown"}
    key = result["results"][0]["job"]["key"]
    prepared = client.post("/prepare", json={"job_key": key}).json()
    assert [step["step"] for step in prepared["steps"]] == ["discover", "score", "research", "tailor", "autofill", "package"]
    assert prepared["cover_letter"]
    assert client.get("/applications").json()[0]["status"] == "ready"
    packet = client.get("/packet", params={"key": key}).json()
    assert "\\documentclass" in packet["resume_tex"]


def test_pasted_description_and_demo_autofill():
    prepared = client.post("/prepare", json={
        "description": "AI Engineer\nPython, PyTorch and RAG required."}).json()
    assert prepared["job"]["source"] == "Pasted"
    form = '<form><input name="full_name"><input name="email"><textarea name="cover_letter"></textarea></form>'
    mapping = client.post("/demo-autofill", json={"html": form}).json()
    assert mapping[0]["value"] == Profile.load().field("name")


def test_validation():
    assert client.get("/jobs?min_score=2").status_code == 400
    assert client.post("/prepare", json={"job_key": "missing"}).status_code == 404
