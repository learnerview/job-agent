from jobagent.job import Job
from jobagent.profile import Profile
from jobagent.tailor import render_resume_tex, tailored_content


def test_tailored_resume_is_valid_latex():
    profile = Profile.load()
    job = Job("RemoteOK", "1", "AI Engineer", "Acme", "Remote", "https://remoteok.com/j/1",
              "", "Python, PyTorch, RAG and FastAPI.", (), None, None, True)
    scored = {"score": 0.8, "covered": ["python", "pytorch"], "missing": [],
              "required": ["python", "pytorch"], "snippet": ""}
    content = tailored_content(profile, job, scored)
    tex = render_resume_tex(profile, job, content, scored)
    assert tex.count("{") == tex.count("}")
    assert profile.field("name") in tex
    assert "AI Engineer" not in tex or "SUMMARY" in tex
    assert "\\end{document}" in tex.strip()
    assert "Acme" in content["cover_letter"]
