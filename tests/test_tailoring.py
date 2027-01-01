from jobagent.job import Job
from jobagent.profile import DEFAULT_PROFILE, Profile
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


def test_tailored_content_leads_with_relevant_project_and_ignores_research():
    profile = Profile(DEFAULT_PROFILE)
    job = Job("RemoteOK", "2", "Backend Engineer Intern", "Acme", "Remote",
              "https://remoteok.com/j/2", "", "Java, Spring Boot and Redis required.",
              ("intern",), None, None, True)
    scored = {"score": 0.8, "covered": ["java", "spring", "redis"], "missing": [],
              "required": ["java", "spring", "redis"], "snippet": ""}
    content = tailored_content(profile, job, scored,
                               context="Wikipedia says Acme makes rockets.",
                               research={"summary": "Acme is a rocket company."})
    combined = content["summary"] + "\n" + content["cover_letter"]
    assert "Wikipedia says" not in combined
    assert "rocket company" not in combined
    assert "Sample Task Queue" in content["cover_letter"]
    assert "Java" in content["summary"]
    assert "Acme" in content["cover_letter"]
    assert "rocket" not in content["summary"].lower()


def test_tailored_skills_follow_job_specific_sql_label():
    profile = Profile(DEFAULT_PROFILE)
    job = Job("RemoteOK", "3", "Software Intern", "Acme", "Remote",
              "https://remoteok.com/j/3", "",
              "Build APIs with Python, FastAPI and PostgreSQL. SQL schema design required.",
              ("intern",), None, None, True)
    scored = {"score": 0.8, "covered": ["python", "fastapi", "sql"], "missing": [],
              "required": ["python", "fastapi", "sql"], "snippet": ""}
    content = tailored_content(profile, job, scored)
    assert "Python" in content["summary"]
    assert "FastAPI" in content["summary"]
    assert "PostgreSQL" in content["summary"]
