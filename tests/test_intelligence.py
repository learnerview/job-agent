import io

import pytest
from fastapi.testclient import TestClient

from jobagent.api import create_app
from jobagent.ingest import extract_text, profile_from_text
from jobagent.profile import Profile
from jobagent.rag import ResumeRAG
from jobagent.research import company_research
from jobagent.store import JobStore

import jobagent.research as research


def test_text_and_docx_extraction():
    assert "Python" in extract_text("resume.txt", b"Python and PyTorch")
    from docx import Document
    document = Document()
    document.add_paragraph("Redis and FastAPI")
    buffer = io.BytesIO()
    document.save(buffer)
    assert "Redis" in extract_text("resume.docx", buffer.getvalue())


def test_profile_extraction(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    data = profile_from_text("ALEX MORGAN\nalex@example.com\n+91 90000 00000\nPython, PyTorch and Redis")
    assert data["email"] == "alex@example.com"
    assert "python" in data["skills"]


def test_profile_normalization_and_missing_file_fallback(tmp_path):
    profile = Profile.load(tmp_path / "missing-profile.json")
    assert profile.field("name")
    assert profile.skills()
    assert isinstance(profile.field("education"), dict)
    normalized = Profile({"name": "Ada", "education": "B.Tech Computer Science",
                          "skills": "Python, FastAPI", "projects": "ignored"})
    assert normalized.field("education")["degree"] == "B.Tech Computer Science"
    assert normalized.field("skills") == ["Python", "FastAPI"]
    assert normalized.field("projects") == []
    assert set(normalized.field("links")) >= {"github", "linkedin"}


def test_rag_ingest_and_retrieve(tmp_path):
    store = JobStore(tmp_path / "agent.sqlite3")
    rag = ResumeRAG(store)
    assert rag.ingest("Built a Redis-backed job queue with Lua scripts.", "resume") >= 1
    sources = rag.retrieve("Redis queue")
    assert sources and sources[0]["source"] == "resume"
    assert "Redis" in rag.answer("Redis queue")["answer"]
    assert rag.answer("Redis queue")["mode"] == "grounded-offline"


def test_rag_reingest_replaces_source_and_ranks_relevant_chunk(tmp_path):
    store = JobStore(tmp_path / "agent.sqlite3")
    rag = ResumeRAG(store)
    rag.ingest("Built a Python FastAPI service with SQLite storage.", "resume")
    rag.ingest("Built a Redis-backed job queue with Lua scripts and retries.", "resume")
    documents = store.all_documents()
    assert len(documents) == 1
    assert "Redis" in documents[0][1]
    rag.ingest("Maintained documentation and release notes.", "notes")
    sources = rag.retrieve("Redis queue Lua")
    assert sources[0]["source"] == "resume"
    assert "Redis" in sources[0]["chunk"]


def test_rag_llm_failure_falls_back_to_grounded_sources(tmp_path, monkeypatch):
    store = JobStore(tmp_path / "agent.sqlite3")
    rag = ResumeRAG(store)
    rag.ingest("Built a Redis-backed job queue with Lua scripts.", "resume")
    monkeypatch.setattr("jobagent.rag.groq_enabled", lambda: True)

    class BrokenChain:
        def invoke(self, question):
            raise RuntimeError("provider unavailable")

    monkeypatch.setattr(ResumeRAG, "chain", property(lambda self: BrokenChain()))
    answer = rag.answer("Redis queue")
    assert answer["mode"] == "grounded-offline"
    assert "Redis" in answer["answer"]


def test_research_uses_public_summary(monkeypatch):
    monkeypatch.setattr(research, "fetch_text", lambda url, hosts: '{"extract":"A technology company.","content_urls":{"desktop":{"page":"https://en.wikipedia.org/wiki/Acme"}}}')
    result = company_research("Acme", "ML Engineer")
    assert result["summary"] == "A technology company."


def test_intake_ask_and_edited_profile(tmp_path):
    client = TestClient(create_app(tmp_path / "api.sqlite3"))
    uploaded = client.post("/intake", files={"file": ("resume.txt", b"ALEX MORGAN\nPython, Redis and FastAPI", "text/plain")})
    assert uploaded.status_code == 200
    assert uploaded.json()["chunks"] >= 1
    edited = client.get("/profile").json()
    edited["name"] = "ALEX K."
    assert client.put("/profile", json=edited).json()["name"] == "ALEX K."
    answer = client.post("/ask", json={"question": "Redis"}).json()
    assert "Redis" in answer["answer"]
