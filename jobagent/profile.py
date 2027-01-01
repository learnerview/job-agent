import json
from pathlib import Path

from .config import PROFILE_PATH

LINK_KEYS = ("github", "linkedin", "leetcode", "codeforces", "codechef")

DEFAULT_PROFILE = {
    "name": "Demo Candidate",
    "phone": "+91 90000 00000",
    "email": "candidate@example.com",
    "location": "Bengaluru, India",
    "links": {
        "github": "https://github.com/example",
        "linkedin": "https://www.linkedin.com/in/example",
        "leetcode": "https://leetcode.com/u/example/",
        "codeforces": "",
        "codechef": "",
    },
    "education": {
        "degree": "B.Tech in Computer Science and Engineering",
        "college": "Example Institute of Technology",
        "location": "Bengaluru, India",
        "graduation": "Expected 2027",
        "cgpa": "8.5/10",
        "gate": "",
    },
    "target_roles": ["Backend", "Java", "Python", "AI / ML", "Software Engineering"],
    "avoid_roles": ["Frontend", "Marketing", "Sales", "Content", "Design", "HR"],
    "skills": [
        "Java", "Spring Boot", "Maven", "JUnit", "Mockito", "Python", "NumPy",
        "pandas", "scikit-learn", "PyTorch", "SQL", "FastAPI", "REST APIs",
        "SQLite", "PostgreSQL", "Redis", "MySQL", "Git", "Docker", "pytest",
        "Data Structures", "Algorithms", "OOP", "Operating Systems", "DBMS",
        "Computer Networks", "System Design",
    ],
    "basic_skills": ["HTML", "CSS", "JavaScript"],
    "projects": [
        {
            "name": "Sample Task Queue",
            "stack": ["Java", "Spring Boot", "Redis", "Maven"],
            "bullets": [
                "Built a sample Redis-backed task queue with priority levels, delayed jobs, "
                "retries and dead-letter handling.",
                "Added atomic job admission with Lua scripts and idempotency keys.",
            ],
        },
        {
            "name": "Sample Timetable Planner",
            "stack": ["Java", "Spring Boot", "PostgreSQL", "Algorithms"],
            "bullets": [
                "Modeled hard and soft scheduling constraints with feasibility checks.",
                "Built a dependency graph and partial re-solve flow for schedule changes.",
            ],
        },
        {
            "name": "Sample Application Tracker",
            "stack": ["Python", "FastAPI", "SQLite", "SQL", "REST APIs", "Docker"],
            "bullets": [
                "Built a sample local-first tracking service with FastAPI endpoints, "
                "SQL persistence and Docker packaging.",
                "Added document search with grounded answers and explicit approval gates.",
            ],
        },
    ],
    "certifications": [],
    "competitive_programming": [],
}


def _clean_string(value):
    return str(value or "").strip()


def _string_list(value):
    if isinstance(value, str):
        value = [part.strip() for part in value.split(",")]
    if not isinstance(value, (list, tuple, set)):
        return []
    return [_clean_string(item) for item in value if _clean_string(item)]


def normalize_profile(data):
    source = dict(data) if isinstance(data, dict) else {}
    raw_links = source.get("links") if isinstance(source.get("links"), dict) else {}
    links = {key: _clean_string(raw_links.get(key)) for key in LINK_KEYS}
    for key, value in raw_links.items():
        if key not in links:
            links[key] = _clean_string(value)

    education = source.get("education")
    if isinstance(education, str):
        education = {"degree": education}
    if not isinstance(education, dict):
        education = {}
    education = {
        "degree": _clean_string(education.get("degree")),
        "college": _clean_string(education.get("college")),
        "location": _clean_string(education.get("location")),
        "graduation": _clean_string(education.get("graduation")),
        "cgpa": _clean_string(education.get("cgpa")),
        "gate": _clean_string(education.get("gate")),
    }

    projects = []
    for project in source.get("projects") or []:
        if not isinstance(project, dict):
            continue
        name = _clean_string(project.get("name"))
        if not name:
            continue
        projects.append({
            "name": name,
            "stack": _string_list(project.get("stack")),
            "bullets": _string_list(project.get("bullets")),
        })

    normalized = dict(source)
    normalized.update({
        "name": _clean_string(source.get("name")) or DEFAULT_PROFILE["name"],
        "phone": _clean_string(source.get("phone")),
        "email": _clean_string(source.get("email")),
        "location": _clean_string(source.get("location")),
        "links": links,
        "education": education,
        "target_roles": _string_list(source.get("target_roles")),
        "avoid_roles": _string_list(source.get("avoid_roles")),
        "skills": _string_list(source.get("skills")),
        "basic_skills": _string_list(source.get("basic_skills")),
        "projects": projects,
        "certifications": _string_list(source.get("certifications")),
        "competitive_programming": _string_list(source.get("competitive_programming")),
    })
    if "raw_excerpt" in normalized:
        normalized["raw_excerpt"] = _clean_string(normalized.get("raw_excerpt"))
    return normalized


class Profile:
    def __init__(self, data):
        self.data = normalize_profile(data)

    @classmethod
    def load(cls, path=PROFILE_PATH):
        path = Path(path)
        if not path.exists():
            return cls(DEFAULT_PROFILE)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            return cls(DEFAULT_PROFILE)
        return cls(data)

    def as_dict(self):
        return self.data

    def skills(self):
        return list(self.data["skills"])

    def skill_lookup(self):
        return {skill.lower(): skill for skill in self.skills()}

    def link(self, name):
        return self.data["links"].get(name, "")

    def field(self, name, default=""):
        return self.data.get(name, default)
