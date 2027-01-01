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


def tailored_content(profile, job, scored, context="", research=None):
    covered = ", ".join(scored["covered"][:8]) or "Python"
    grounding = " ".join(plain(context).split()[:45])
    company_note = plain((research or {}).get("summary", ""))[:180]
    education = profile.field("education", {}) or {}
    degree = education.get("degree") or "Computer Science"
    college = education.get("college") or ""
    education_phrase = f"{degree} candidate" + (f" from {college}" if college else "")
    summary = (f"{education_phrase} targeting {job.title} roles. Hands-on with {covered}, "
               f"with production-minded applications, tested delivery and clear technical communication.")
    if grounding:
        summary += f" Resume evidence: {grounding}."
    cover = (f"Dear Hiring Manager,\n\nI am applying for the {job.title} role at {job.company}. "
             f"My resume-aligned skills include {covered}, and I have applied them in end-to-end "
             f"projects with REST APIs, persistent storage and automated tests.\n\n"
             f"My strongest relevant work is JobAgent: it discovers live postings, scores fit against a "
             f"resume-derived profile, retrieves evidence from my resume with RAG, researches the company, "
             f"generates tailored application material and autofills common form fields. "
             f"I also bring Spring Boot, Redis and SQL engineering experience from software projects.")
    if company_note:
        cover += f"\n\nI noted that {company_note}"
    signature = " | ".join(part for part in (profile.field("email"), profile.link("linkedin")) if part)
    cover += (f"\n\nI would welcome the chance to discuss how I can contribute.\n\n"
              f"Sincerely,\n{profile.field('name')}" + (f"\n{signature}" if signature else ""))
    if groq_enabled():
        llm_summary = _groq("Write one tight resume summary under 55 words. No bullets.",
                            f"Profile: {profile.field('name')}, {education_phrase}. "
                            f"Skills: {covered}. Job: {job.title}. Description: {job.description}. "
                            f"Resume evidence: {plain(context)}", 120)
        llm_cover = _groq("Write a concise cover letter under 180 words. No invented facts.",
                          f"Job: {job.title} at {job.company}. Skills: {covered}. "
                          f"Description: {job.description}. Research: {company_note}. "
                          f"Resume evidence: {plain(context)}", 260)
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
    projects = sorted(data.get("projects") or [],
                      key=lambda project: -len({canonical_skill(skill) for skill in project.get("stack", [])} & required))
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
