import re

from .config import MIN_MONTHLY_STIPEND
from .jobtime import age_days
from .stipend import meets_stipend

ALIASES = {
    "python": ("python",), "numpy": ("numpy",), "pandas": ("pandas",),
    "scikit-learn": ("scikit-learn", "sklearn", "scikit learn"),
    "fastapi": ("fastapi", "fast api"), "sql": ("sql", "postgres", "postgresql", "mysql", "sqlite"),
    "git": ("git", "github"), "docker": ("docker", "container"),
    "pytest": ("pytest", "unit test"), "pytorch": ("pytorch", "torch"),
    "tensorflow": ("tensorflow",), "transformers": ("transformer", "hugging face"),
    "cnn": ("cnn", "convolutional"), "rag": ("rag", "retrieval augmented"),
    "llm": ("llm", "large language model", "generative ai"),
    "rest api": ("rest api", "rest apis", "restful", "restful api", "restful apis"),
    "java": ("java",),
    "spring": ("spring", "spring boot", "springboot", "spring framework", "spring mvc", "spring data jpa"),
    "redis": ("redis",), "junit": ("junit",), "mockito": ("mockito",), "maven": ("maven",),
    "lua": ("lua",), "oop": ("oop", "object oriented"),
    "dbms": ("dbms", "database management"), "operating systems": ("operating systems", "operating system"),
    "computer networks": ("computer networks", "computer network", "networking"),
    "dsa": ("dsa", "data structures", "algorithms"), "javascript": ("javascript", "js"),
    "html": ("html",), "css": ("css",), "react": ("react", "react.js", "reactjs"),
    "node": ("node", "node.js", "nodejs"), "aws": ("aws", "amazon web services"),
    "linux": ("linux",), "kubernetes": ("kubernetes", "k8s"), "kafka": ("kafka",),
    "microservices": ("microservices", "microservice"),
    "system design": ("system design", "system architecture"),
    "intern": ("intern", "internship", "trainee", "fresher"),
    "sde": ("sde", "software engineer", "software development engineer", "software developer"),
}

ROLE_TERMS = {
    "ai": ["python", "scikit-learn", "pytorch", "numpy", "pandas", "llm", "rag", "transformers"],
    "ml": ["python", "scikit-learn", "numpy", "pandas", "sql", "pytorch"],
    "dl": ["python", "pytorch", "tensorflow", "cnn", "transformers"],
    "backend": ["python", "fastapi", "sql", "docker", "rest api", "git", "java", "spring"],
    "sde": ["sde", "intern"],
}

ROLE_CONTEXT = {"intern", "sde"}
TECH_TERMS = ("software", "sde", "developer", "backend", "frontend", "full stack", "fullstack",
              "java", "python", "spring", "react", "node", "machine learning", "data science",
              "artificial intelligence", "ai", "ml", "data", "analytics", "cloud", "devops",
              "security", "cyber", "quality assurance", "qa", "automation", "database",
              "android", "ios", "mobile", "platform", "site reliability", "it", "technical",
              "engineer")
INTERN_TERMS = ("intern", "internship", "trainee", "fresher")
SDE_ROLES = {"sde", "tech-intern", "tech intern", "software intern", ""}
ROLE_FAMILY_TERMS = (
    ("fullstack", ("full stack", "fullstack", "full-stack")),
    ("data", ("data science", "data analytics", "data analyst", "machine learning",
              "artificial intelligence", "analytics", "ai", "ml", "nlp")),
    ("frontend", ("frontend", "front end", "front-end", "react", "next.js", "vue",
                  "angular", "ui/ux", "ui developer", "ui engineer", "web developer",
                  "web engineer", "css", "html", "javascript")),
    ("security", ("security", "cyber", "threat", "penetration", "soc analyst")),
    ("mobile", ("mobile", "android", "ios", "flutter", "react native")),
    ("qa", ("quality assurance", "qa", "test automation", "sdet")),
    ("backend", ("backend", "back end", "back-end", "java", "spring", "api",
                 "microservice", "server", "fastapi", "django", "flask", "node")),
    ("software", ("software", "sde", "developer", "engineer", "programmer",
                  "technical staff")),
)
ROLE_PREFERENCE_TERMS = (
    ("fullstack", ("full stack", "fullstack", "full-stack")),
    ("frontend", ("frontend", "front end", "front-end", "react", "ui", "ux", "web")),
    ("data", ("ai", "ml", "machine learning", "data science", "data", "analytics")),
    ("security", ("security", "cyber")),
    ("mobile", ("mobile", "android", "ios")),
    ("qa", ("qa", "quality assurance", "test automation")),
    ("backend", ("backend", "back end", "back-end", "java", "spring", "python",
                 "api", "server")),
    ("software", ("software", "sde", "software engineering", "software development")),
)
NON_TECH_TITLE_TERMS = (
    "marketing", "sales", "content", "human resources", "hr", "recruiter", "recruiting",
    "legal", "finance", "accounting", "auditor", "audit", "operations", "support", "success",
    "designer", "design", "communications", "growth", "partnership", "payroll", "procurement",
    "supply chain", "compliance", "business development", "data entry", "talent acquisition",
    "brand",
)
STRONG_CONTEXT = re.compile(
    r"(required|requirement|must[\s-]?have|essential|proficien|experience with|knowledge of|"
    r"hands[\s-]?on|strong in|familiarity with|expertise in|skilled in)", re.IGNORECASE)


def _normalize(value):
    text = str(value or "").lower().replace("&", " and ")
    text = re.sub(r"[^a-z0-9+#.\s-]+", " ", text)
    return " ".join(text.split())


ALIAS_LOOKUP = {}
for _key, _aliases in ALIASES.items():
    ALIAS_LOOKUP[_normalize(_key)] = _key
    for _alias in _aliases:
        ALIAS_LOOKUP[_normalize(_alias)] = _key


def canonical_skill(value):
    normalized = _normalize(value)
    candidates = [normalized]
    without_version = re.sub(r"\s+v?\d+(?:\.\d+)*$", "", normalized)
    if without_version != normalized:
        candidates.append(without_version)
    for candidate in candidates:
        if candidate in ALIAS_LOOKUP:
            return ALIAS_LOOKUP[candidate]
        if candidate.endswith("s") and candidate[:-1] in ALIAS_LOOKUP:
            return ALIAS_LOOKUP[candidate[:-1]]
    return normalized


def _mentions(skill, text):
    for alias in ALIASES.get(skill, (skill,)):
        if re.search(r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])", text):
            return True
    return False


def _first_mention(skill, text):
    for alias in ALIASES.get(skill, (skill,)):
        match = re.search(r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])", text)
        if match:
            return match.start()
    return None


def job_text(job):
    return " ".join([job.title, " ".join(job.tags), job.description]).lower()


def is_tech_intern(job):
    title = (job.title or "").lower()
    primary_title = re.split(r"\s*[,;|–—]\s*|\s+-\s+", title, maxsplit=1)[0]
    if any(_mentions(term, primary_title) for term in NON_TECH_TITLE_TERMS):
        return False
    return (any(_mentions(term, title) for term in INTERN_TERMS)
            and any(_mentions(term, title) for term in TECH_TERMS))


def job_family(job):
    title = (job.title or "").lower()
    for family, terms in ROLE_FAMILY_TERMS:
        if any(_mentions(term, title) for term in terms):
            return family
    tags = " ".join(str(tag) for tag in job.tags or []).lower()
    for family, terms in ROLE_FAMILY_TERMS:
        if any(_mentions(term, tags) for term in terms):
            return family
    return "other"


def _preference_families(labels):
    families = set()
    for label in labels or []:
        normalized = _normalize(label)
        for family, terms in ROLE_PREFERENCE_TERMS:
            if any(_mentions(term, normalized) for term in terms):
                families.add(family)
                break
    return families


def preference_for(job, profile=None):
    family = job_family(job)
    if profile is None:
        return "unknown", family
    targets = _preference_families(profile.field("target_roles", []) or [])
    avoids = _preference_families(profile.field("avoid_roles", []) or [])
    if family in avoids:
        return "avoid", family
    if not targets:
        return "unknown", family
    if family in targets:
        return "target", family
    if family == "software" and targets:
        return "target", family
    return "outside", family


def role_matches(job, role):
    key = (role or "").lower()
    if key in {"sde", "tech-intern", "tech intern", "software intern"}:
        return is_tech_intern(job)
    text = job_text(job)
    terms = ROLE_TERMS.get(key)
    if terms is None:
        terms = [part for part in re.findall(r"[a-z0-9+#]+", (role or "").lower()) if len(part) > 2]
        if not terms:
            return True
        return any(_mentions(term, text) for term in terms)
    return sum(_mentions(term, text) for term in terms) >= 2


def _candidate_skills(skills):
    return {canonical_skill(skill) for skill in skills if str(skill).strip()}


def _requirements(job):
    text = job_text(job)
    title_text = " ".join([job.title or "", " ".join(job.tags)]).lower()
    found = []
    for skill in ALIASES:
        if skill in ROLE_CONTEXT:
            continue
        position = _first_mention(skill, text)
        if position is None:
            continue
        required = _mentions(skill, title_text) or _has_strong_context(skill, text)
        found.append((position, skill, "required" if required else "preferred"))
    found.sort()
    levels = {skill: level for _, skill, level in found}
    required_count = sum(level == "required" for level in levels.values())
    if required_count == 0 and levels:
        for _, skill, _ in found[:min(3, len(found))]:
            levels[skill] = "required"
    return levels


def _has_strong_context(skill, text):
    for alias in ALIASES.get(skill, (skill,)):
        pattern = re.compile(r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])")
        for match in pattern.finditer(text):
            before = text[max(0, match.start() - 90):match.start()]
            after = text[match.end():match.end() + 35]
            if STRONG_CONTEXT.search(before) or STRONG_CONTEXT.search(after):
                return True
    return False


def _profile_sources(skill, profile):
    if profile is None:
        return []
    sources = []
    for project in profile.field("projects", []) or []:
        name = str(project.get("name") or "Project")
        text = " ".join([name, " ".join(str(item) for item in project.get("stack", []) or []),
                         " ".join(str(item) for item in project.get("bullets", []) or [])]).lower()
        if _mentions(skill, text):
            sources.append(name)
    for label, value in (("Certification", profile.field("certifications", []) or []),
                         ("Competitive programming", profile.field("competitive_programming", []) or [])):
        text = " ".join(str(item) for item in value).lower()
        if _mentions(skill, text):
            sources.append(label)
    return sources[:3]


def _role_score(job, role, profile=None):
    title = (job.title or "").lower()
    key = (role or "sde").lower()
    if key in SDE_ROLES:
        if is_tech_intern(job):
            preference, family = preference_for(job, profile)
            if preference == "avoid":
                return 1.0, f"{family.title()} role is outside your saved role preferences"
            if preference == "outside":
                return 2.6, f"{family.title()} internship is outside your target roles"
            if family in {"software", "backend"}:
                return 5.0, "Direct software/backend internship match"
            if family == "fullstack":
                return 4.6, "Full-stack internship with backend overlap"
            if family == "data":
                return 4.4, "Data/AI internship within your target roles"
            if family == "frontend":
                return 3.0, "Frontend internship; your frontend evidence is only basic"
            return 4.2, "Adjacent technical internship"
        if any(_mentions(term, title) for term in INTERN_TERMS) and \
                any(_mentions(term, title) for term in TECH_TERMS):
            return 3.8, "Technical internship with a non-SDE title"
        if any(_mentions(term, title) for term in INTERN_TERMS):
            return 2.2, "Internship title is outside the engineering track"
        if any(_mentions(term, title) for term in TECH_TERMS):
            return 2.0, "Technical role is not an internship"
        return 1.2, "Neither an internship nor a technical role"
    if role_matches(job, role):
        return 4.5, f"Matches the requested {role} role family"
    return 1.5, f"Outside the requested {role} role family"


def _stipend_score(job):
    stipend = meets_stipend(job, MIN_MONTHLY_STIPEND)
    amount = stipend["monthly"]
    source = stipend["source"]
    if source == "job" and amount is not None:
        if amount >= 40000:
            return 5.0, 95, f"₹{amount:,}/month explicit; comfortably above target"
        if amount >= 30000:
            return 4.2, 95, f"₹{amount:,}/month explicit; above target"
        if amount >= MIN_MONTHLY_STIPEND:
            return 3.3, 95, f"₹{amount:,}/month explicit; meets target"
        return 1.4, 95, f"₹{amount:,}/month explicit; below target"
    if source == "benchmark" and amount is not None:
        return 2.8, 60, f"₹{amount:,}/month company estimate; verify in the posting"
    return 2.0, 30, "Stipend not stated and no company estimate available"


def _freshness_score(job, now=None):
    days = age_days(job.posted_at, now=now)
    if days is None:
        return 2.5, 30, "Posting date unavailable"
    rounded = int(days)
    if rounded <= 7:
        return 5.0, 95, f"Posted {rounded}d ago"
    if rounded <= 14:
        return 4.2, 95, f"Posted {rounded}d ago"
    if rounded <= 30:
        return 3.3, 90, f"Posted {rounded}d ago"
    if rounded <= 60:
        return 2.3, 85, f"Posted {rounded}d ago; verify it is still open"
    if rounded <= 90:
        return 1.5, 85, f"Posted {rounded}d ago; stale risk"
    return 1.0, 85, f"Posted {rounded}d ago; high stale risk"


def score_job(job, skills, profile=None, role="sde", now=None):
    text = job_text(job)
    have = _candidate_skills(skills)
    levels = _requirements(job)
    required = list(levels)
    covered = [skill for skill in required if skill in have]
    missing = [skill for skill in required if skill not in have]

    weights = {"required": 2.0, "preferred": 1.0}
    total_weight = sum(weights[levels[skill]] for skill in required)
    covered_weight = sum(weights[levels[skill]] for skill in covered)
    coverage = covered_weight / total_weight if total_weight else 0.0
    skill_score = 1.0 + 4.0 * coverage if required else 3.0
    skill_confidence = 90 if skills else 55

    evidence = []
    demonstrated = 0
    evidence_sources = set()
    for skill in required:
        sources = _profile_sources(skill, profile)
        if sources:
            status = "demonstrated"
            demonstrated += 1
            evidence_sources.update(sources)
        elif skill in have:
            status = "listed"
        else:
            status = "missing"
        evidence.append({"skill": skill, "status": status, "sources": sources})

    if profile is None:
        evidence_score, evidence_confidence = (2.1, 35) if covered else (1.4, 35)
    elif demonstrated and demonstrated >= max(2, len(covered) // 2):
        evidence_score, evidence_confidence = 4.6, 90
    elif demonstrated:
        evidence_score, evidence_confidence = 3.6, 85
    elif covered:
        evidence_score, evidence_confidence = 2.5, 60
    else:
        evidence_score, evidence_confidence = 1.4, 70

    role_score, role_detail = _role_score(job, role, profile)
    preference, family = preference_for(job, profile)
    stipend_score, stipend_confidence, stipend_detail = _stipend_score(job)
    freshness_score, freshness_confidence, freshness_detail = _freshness_score(job, now=now)

    rubric = [
        {"key": "skills", "label": "Skill requirements", "score": round(skill_score, 2), "weight": 0.40,
         "confidence": skill_confidence,
         "detail": f"{len(covered)}/{len(required)} requirements covered"
                   + (" (weighted by importance)" if required else "; no explicit skills detected")},
        {"key": "evidence", "label": "Profile evidence", "score": round(evidence_score, 2), "weight": 0.25,
         "confidence": evidence_confidence,
         "detail": f"{demonstrated}/{len(covered)} covered skills demonstrated in projects"
                   if covered else "No matched skill evidence to verify"},
        {"key": "role", "label": "Role alignment", "score": round(role_score, 2), "weight": 0.15,
         "confidence": 95, "detail": role_detail},
        {"key": "stipend", "label": "Stipend quality", "score": round(stipend_score, 2), "weight": 0.10,
         "confidence": stipend_confidence, "detail": stipend_detail},
        {"key": "freshness", "label": "Posting freshness", "score": round(freshness_score, 2), "weight": 0.10,
         "confidence": freshness_confidence, "detail": freshness_detail},
    ]
    overall = round(sum(item["score"] * item["weight"] for item in rubric), 2)
    confidence = round(sum(item["confidence"] * item["weight"] for item in rubric))
    is_sde_scope = (role or "sde").lower() in SDE_ROLES
    internship_scope = any(_mentions(term, (job.title or "").lower()) for term in INTERN_TERMS)
    if is_sde_scope and not internship_scope:
        overall = min(overall, 3.0)
    if is_sde_scope and preference == "avoid":
        overall = min(overall, 2.4)
    elif is_sde_scope and preference == "outside":
        overall = min(overall, 3.2)
    overall = round(overall, 2)
    normalized = round((overall - 1.0) / 4.0, 2)

    if overall >= 4.0 and confidence >= 50:
        recommendation, fit_label = "Apply", "Strong fit"
    elif overall >= 3.3:
        recommendation, fit_label = "Consider", "Good fit"
    elif overall >= 2.6:
        recommendation, fit_label = "Research first", "Stretch fit"
    else:
        recommendation, fit_label = "Skip", "Weak fit"

    preference_note = ""
    if is_sde_scope and preference == "avoid":
        preference_note = f" This {family} role is outside your saved role preferences."
    elif is_sde_scope and preference == "outside":
        preference_note = f" This {family} role is outside your target roles."
    summary = (f"{overall:.1f}/5 {fit_label.lower()}: {len(covered)}/{len(required)} requirements covered, "
               f"{demonstrated} demonstrated in your profile. {stipend_detail}. {freshness_detail}."
               f"{preference_note}")
    return {
        "score": normalized,
        "overall": overall,
        "confidence": confidence,
        "recommendation": recommendation,
        "fit_label": fit_label,
        "preference": preference,
        "role_family": family,
        "summary": summary,
        "rubric": rubric,
        "covered": covered,
        "missing": missing,
        "required": required,
        "evidence": evidence,
        "strengths": [item["skill"] for item in evidence if item["status"] == "demonstrated"][:5],
        "gaps": missing[:5],
        "unknowns": [item["skill"] for item in evidence if item["status"] == "listed"][:5],
        "snippet": " ".join(text.split()[:45]),
    }


def rank_jobs(jobs, role, skills, min_score=0.4, limit=30, profile=None,
              exclude_avoided=True, now=None):
    ranked = []
    is_sde_scope = (role or "sde").lower() in SDE_ROLES
    for job in jobs:
        if not role_matches(job, role):
            continue
        if exclude_avoided and is_sde_scope and preference_for(job, profile)[0] == "avoid":
            continue
        scored = score_job(job, skills, profile=profile, role=role, now=now)
        if scored["score"] < min_score:
            continue
        ranked.append({"job": job, **scored})
    ranked.sort(key=lambda item: (item["score"], item["job"].posted_at), reverse=True)
    return ranked[:limit]
