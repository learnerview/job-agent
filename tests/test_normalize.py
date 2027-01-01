from jobagent.normalize import collect_jobs

REMOTE = [{"description": "ignore"}, {
    "id": "1", "position": "ML Engineer", "company": "Acme", "location": "Remote",
    "url": "https://remoteok.com/remote-jobs/ml-1", "date": "2026-11-29",
    "description": "<p>Python, PyTorch and RAG.</p>", "tags": ["python"], "salary_min": 1000,
}]
ARBEIT = {"data": [{
    "slug": "ml-2", "title": "AI Engineer", "company_name": "Beta", "location": "Berlin",
    "url": "https://www.arbeitnow.com/jobs/ml-2", "created_at": "1796000000",
    "description": "Scikit-learn, FastAPI and SQL.", "tags": ["Remote"], "remote": True,
}]}


def fake_fetcher(url):
    return REMOTE if "remoteok" in url else ARBEIT


def test_collect_jobs_from_both_apis():
    jobs = collect_jobs(fake_fetcher)
    assert len(jobs) == 2
    assert jobs[0].source == "RemoteOK" and jobs[0].description == "Python, PyTorch and RAG."
    assert jobs[1].source == "Arbeitnow" and jobs[1].company == "Beta"
    assert jobs[1].posted_at.startswith("2026-11-30T")


def test_unsafe_url_dropped():
    payload = [{"id": "9", "position": "X", "url": "javascript:alert(1)", "description": "Python"}]
    assert collect_jobs(lambda url: payload if "remoteok" in url else {"data": []}) == []
