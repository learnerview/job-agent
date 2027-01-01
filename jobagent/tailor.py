import json
import os
import re
import urllib.request

from .config import GROQ_MODEL, MAX_TEXT_LENGTH, groq_enabled
from .match import canonical_skill

SPECIAL = {"\\": "\\textbackslash{}", "&": "\\&", "%": "\\%", "$": "\\$", "#": "\\#",
           "_": "\\_", "{": "\\{", "}": "\\}", "~": "\\textasciitilde{}", "^": "\\textasciicircum{}"}

PREAMBLE = r"""\documentclass[11pt,a4paper]{article}
\usepackage[a4paper,margin=0.62in,top=0.48in,bottom=0.48in]{geometry}
\usepackage[T1]{fontenc}
\usepackage[default]{lato}
\usepackage{enumitem}
\usepackage{titlesec}
\usepackage[hidelinks]{hyperref}
\pagestyle{empty}
\setlength{\parindent}{0pt}
\titleformat{\section}{\large\bfseries}{}{0em}{}[\titlerule]
\setlist[itemize]{leftmargin=13pt,itemsep=1.5pt,topsep=2pt,parsep=0pt}
\newcommand{\projectHeading}[3]{\textbf{#1} \hfill {\small #2}\\
\textit{#3}}
\newcommand{\resumeLink}[2]{\href{#1}{\underline{#2}}}
"""


def tex(value):
    return "".join(SPECIAL.get(char, char) for char in str(value))


def plain(value):
    text = re.sub(r"\\[A-Za-z]+", " ", str(value or ""))
    return " ".join(text.replace("{", " ").replace("}", " ").split())


def _groq(system, user, max_tokens):
    key = os.getenv("GROQ_API_KEY")
    if not key:
        return None
    body = json.dumps({"model": GROQ_MODEL, "max_tokens": max_tokens,
                       "messages": [{"role": "system", "content": system},
                                    {"role": "user", "content": user[:MAX_TEXT_LENGTH]}]}).encode("utf-8")
    request = urllib.request.Request("https://api.groq.com/openai/v1/chat/completions", data=body,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            payload = json.loads(response.read(200000).decode("utf-8"))
        return payload["choices"][0]["message"]["content"].strip()
    except Exception:
        return None


def _lower_first(value):
    text = str(value or "")
    return text[:1].lower() + text[1:] if text else text


def _clean_sentence(value, limit=220):
    text = " ".join(str(value or "").split()).rstrip(".")
    if len(text) <= limit:
        return text
    clipped = text[:limit].rsplit(" ", 1)[0].rstrip(",;:")
    return clipped + "..."


def _education_parts(profile):
    education = profile.field("education", {}) or {}
    degree = " ".join(str(education.get("degree") or "Computer Science").split())
    college = " ".join(str(education.get("college") or "").split())
    facts = []
    cgpa = " ".join(str(education.get("cgpa") or "").split())
    gate = " ".join(str(education.get("gate") or "").split())
    if cgpa:
        facts.append(f"CGPA {cgpa}")
    if gate:
        facts.append(gate)
    graduation = " ".join(str(education.get("graduation") or "").split())
    if graduation:
        facts.append(_lower_first(graduation))
    return degree, college, facts


def _role_title(job):
    title = " ".join(str(job.title or "role").split())
    if ", " in title and len(title) > 70:
        title = title.split(", ", 1)[0]
    if len(title) > 90:
        title = title[:87].rsplit(" ", 1)[0] + "..."
    return title


def _join_skills(skills):
    if not skills:
        return ""
    if len(skills) == 1:
        return skills[0]
    return ", ".join(skills[:-1]) + " and " + skills[-1]


def _skill_labels(profile, scored, job, limit=6):
    data = profile.as_dict()
    covered, seen = [], set()
    for skill in scored.get("covered", []):
        canon = canonical_skill(skill)
        if canon and canon not in seen:
            seen.add(canon)
            covered.append(canon)
    if not covered:
        for skill in profile.skills():
            canon = canonical_skill(skill)
            if canon and canon not in seen:
                seen.add(canon)
                covered.append(canon)
            if len(covered) >= limit:
                break
    if not covered:
        return []
    pool = list(profile.skills())
    pool.extend(data.get("basic_skills") or [])
    for project in data.get("projects") or []:
        pool.extend(project.get("stack") or [])
    job_text = " ".join([job.title or "", " ".join(job.tags or []),
                         job.description or ""]).lower()
    labels = {}
    for index, raw in enumerate(pool):
        label = " ".join(str(raw or "").split())
        if not label:
            continue
        canon = canonical_skill(label)
        if canon not in seen:
            continue
        position = job_text.find(label.lower())
        key = (position if position >= 0 else len(job_text) + 1, len(label), index)
        if canon not in labels or key < labels[canon][0]:
            labels[canon] = (key, label)
    ordered = []
    for canon in covered:
        label = labels.get(canon, (None, canon))[1]
        if label.lower() not in {item.lower() for item in ordered}:
            ordered.append(label)
        if len(ordered) >= limit:
            break
    return ordered


def _ranked_projects(profile, scored):
    required = {canonical_skill(skill) for skill in scored.get("required", [])}
    ranked = []
    for index, project in enumerate(profile.field("projects", []) or []):
        stack = {canonical_skill(skill) for skill in project.get("stack", [])}
        ranked.append((len(stack & required), index, project))
    ranked.sort(key=lambda item: (-item[0], item[1]))
    return [item[2] for item in ranked]


def _project_phrase(project, limit=220):
    name = " ".join(str(project.get("name") or "Project").split())
    bullets = [str(item).strip() for item in project.get("bullets", []) if str(item).strip()]
    if not bullets:
        stack = ", ".join(str(item).strip() for item in project.get("stack", [])[:4] if str(item).strip())
        return f"Worked on {name}" + (f" using {stack}." if stack else ".")
    bullet = _clean_sentence(bullets[0], limit)
    sentence = f"In {name}, I {_lower_first(bullet)}"
    return sentence if sentence.endswith((".", "!", "?")) else sentence + "."


def _llm_profile_facts(profile, projects, skills, cp, degree, college, education_facts):
    parts = [f"Name: {profile.field('name')}",
             f"Education: {degree} at {college}; {', '.join(education_facts)}",
             f"Skills: {', '.join(skills)}"]
    for project in projects:
        bullets = " ".join(str(item) for item in project.get("bullets", [])[:3])
        stack = ", ".join(str(item) for item in project.get("stack", []))
        parts.append(f"Project {project.get('name')} ({stack}): {bullets}")
    if cp:
        parts.append("Competitive programming: " + "; ".join(cp))
    return " ".join(parts)


def tailored_content(profile, job, scored, context="", research=None):
    degree, college, education_facts = _education_parts(profile)
    role = _role_title(job)
    company = " ".join(str(job.company or "the company").split())
    skills = _skill_labels(profile, scored, job)
    projects = _ranked_projects(profile, scored)
    cp = [str(item).strip() for item in (profile.field("competitive_programming", []) or [])
          if str(item).strip()]

    education_line = f"{degree} candidate" + (f" at {college}" if college else "")
    if education_facts:
        education_line += f"; {', '.join(education_facts)}"
    summary = f"{education_line}. Targeting the {role} role at {company}"
    summary += f", with hands-on skills in {_join_skills(skills)}." if skills else "."
    project_names = [" ".join(str(project.get("name") or "").split()) for project in projects]
    project_names = [name for name in project_names if name]
    if project_names:
        summary += f" Relevant project work: {', '.join(project_names[:3])}."
    if cp:
        summary += f" Competitive programming: {cp[0]}."

    intro = f"I am applying for the {role} role at {company}. I am pursuing a {degree}"
    if college:
        intro += f" at {college}"
    if education_facts:
        intro += f" ({'; '.join(education_facts)})"
    intro += "."
    if skills:
        intro += f" My hands-on project experience covers {_join_skills(skills)}."
    paragraphs = ["Dear Hiring Manager,", intro]
    project_sentences = [_project_phrase(project) for project in projects[:2]]
    if project_sentences:
        paragraphs.append(" ".join(project_sentences))
    paragraphs.append(f"I would welcome the opportunity to discuss how I can contribute to {company}. "
                      f"Thank you for your time and consideration.")
    signature_links = " | ".join(part for part in (profile.field("email"), profile.link("linkedin")) if part)
    paragraphs.append("Sincerely,\n" + str(profile.field("name") or "Candidate")
                      + (f"\n{signature_links}" if signature_links else ""))
    cover = "\n\n".join(paragraphs)

    if groq_enabled():
        facts = _llm_profile_facts(profile, projects, skills, cp, degree, college, education_facts)
        llm_summary = _groq(
            "Write a concise resume summary under 65 words. Use only the facts provided. "
            "Do not invent employers, metrics, experience, or technologies.",
            f"Facts: {facts}. Target role: {role} at {company}. Description: {job.description}", 130)
        llm_cover = _groq(
            "Write a concise cover letter under 200 words addressed to Hiring Manager. "
            "Use only the facts provided. Do not invent metrics, prior internships, or experience. "
            "Avoid generic company trivia.",
            f"Facts: {facts}. Target role: {role} at {company}. Description: {job.description}", 320)
        summary = llm_summary or summary
        cover = llm_cover or cover
    return {"summary": summary, "cover_letter": cover}


def _safe_href(value):
    url = str(value or "").strip()
    return url if re.match(r"^https?://", url, re.IGNORECASE) else ""


def render_resume_tex(profile, job, content, scored):
    data = profile.as_dict()
    education = data.get("education") or {}
    required = {canonical_skill(skill) for skill in scored["required"]}
    projects = _ranked_projects(profile, scored)
    skills = data.get("skills") or []
    ordered = [skill for skill in skills if canonical_skill(skill) in required] + \
              [skill for skill in skills if canonical_skill(skill) not in required]
    links = data.get("links") or {}
    contact_parts = [tex(data.get("phone", "")), tex(data.get("email", ""))]
    contact_line = " $|$ ".join(part for part in contact_parts if part)
    link_entries = []
    for label, key in (("GitHub", "github"), ("LinkedIn", "linkedin"), ("LeetCode", "leetcode")):
        url = _safe_href(links.get(key))
        if url:
            link_entries.append(f"\\resumeLink{{{url}}}{{{label}}}")
    link_line = " $|$ ".join(link_entries)
    bullets = []
    for project in projects:
        bullets.append(f"  \\projectHeading{{{tex(project.get('name', ''))}}}{{}}{{{tex(', '.join(project.get('stack', [])))}}}")
        bullets.append("  \\begin{itemize}")
        for bullet in project.get("bullets", []):
            bullets.append(f"    \\item {tex(bullet)}")
        bullets.append("  \\end{itemize}\n")
    certs = "\n".join(f"  \\item {tex(item)}" for item in data.get("certifications", []))
    certification_section = (f"\\section{{CERTIFICATIONS}}\n\\begin{{itemize}}\n{certs}\n\\end{{itemize}}\n"
                             if certs else "")
    education_bits = []
    if education.get("degree") or education.get("graduation"):
        education_bits.append(f"\\textbf{{{tex(education.get('degree', ''))}}} \\hfill "
                              f"{{\\small {tex(education.get('graduation', ''))}}}\\\\")
    if education.get("college") or education.get("location"):
        education_bits.append(f"\\textit{{{tex(education.get('college', ''))}}} \\hfill "
                              f"{{\\small {tex(education.get('location', ''))}}}\\\\")
    if education.get("cgpa") or education.get("gate"):
        education_bits.append(f"\\textbf{{CGPA:}} {tex(education.get('cgpa', ''))} \\hfill "
                              f"\\textbf{{{tex(education.get('gate', ''))}}}")
    return PREAMBLE + f"""\\begin{{document}}
\\begin{{center}}
  {{\\LARGE \\textbf{{{tex(data.get('name', 'Candidate'))}}}}}\\\\[4pt]
  {contact_line}\\\\[3pt]
  {link_line}
\\end{{center}}
\\section{{SUMMARY}}
{tex(content['summary'])}
\\section{{EDUCATION}}
{chr(10).join(education_bits)}
\\section{{TECHNICAL SKILLS}}
\\textbf{{Skills:}} {tex(', '.join(ordered))}
\\section{{PROJECTS}}
{chr(10).join(bullets)}
{certification_section}\\end{{document}}
"""
