from jobagent.fetch import FetchError, fetch_json, _validate
from jobagent.normalize import job_from_text, strip_html

import pytest


def test_arbitrary_host_rejected():
    with pytest.raises(FetchError):
        fetch_json("https://evil.example.com/api")


def test_private_address_rejected():
    with pytest.raises(FetchError):
        _validate("https://127.0.0.1/admin")


def test_html_stripping():
    assert strip_html("<p>Python <b>and</b> SQL</p>") == "Python and SQL"


def test_pasted_job_becomes_saved_job():
    job = job_from_text("AI Engineer\nPython, PyTorch, RAG and FastAPI.")
    assert job.title == "AI Engineer"
    assert job.source == "Pasted"
    assert job.key.startswith("Pasted:")
