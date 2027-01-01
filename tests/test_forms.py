from jobagent.forms import autofill, parse_form
from jobagent.job import Job
from jobagent.profile import Profile
from jobagent.web import DEMO_FORM


def test_parse_and_autofill_demo_form():
    fields = parse_form(DEMO_FORM)
    assert len(fields) == 10
    profile = Profile.load()
    job = Job("RemoteOK", "1", "ML Engineer", "Acme", "Remote", "https://remoteok.com/j/1",
              "", "Python and PyTorch", (), None, None, True)
    scored = {"covered": ["python", "pytorch"], "missing": [], "required": ["python", "pytorch"]}
    result = autofill(fields, profile, job, scored, "Cover letter text")
    values = {item["name"]: item for item in result}
    assert values["full_name"]["value"] == profile.field("name")
    assert values["email"]["value"] == profile.field("email")
    assert values["position"]["value"] == "ML Engineer"
    assert values["resume"]["status"] == "manual"
    assert values["work_authorized"]["status"] == "manual"
