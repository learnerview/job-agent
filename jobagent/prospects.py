import hashlib

from .company import india_location
from .job import Job
from .outreach import load_contacts
from .stipend import benchmark_for, load_benchmarks

DEFAULT_PROSPECT_TITLE = "Software Engineer Intern"


def build_prospects(companies, contacts=None, benchmarks=None, min_stipend=25000,
                    title=DEFAULT_PROSPECT_TITLE, hr_only=True):
    contacts = contacts if contacts is not None else load_contacts()
    benchmarks = benchmarks if benchmarks is not None else load_benchmarks()
    jobs = []
    for company in companies:
        if not company.name:
            continue
        contact = contacts.get(company.name.strip().lower())
        if not contact:
            continue
        if hr_only and str(contact.get("type", "")).lower() != "hr":
            continue
        benchmark = benchmark_for(company.name, benchmarks)
        if min_stipend > 0 and (benchmark or 0) < min_stipend:
            continue
        description = (
            f"Speculative internship application for the {title} role at {company.name}. "
            "Focus areas: Java, Spring Boot, backend development, REST APIs, SQL, and testing. "
            f"Company benchmark stipend: INR {benchmark or 0:,}/month."
        )
        external_id = hashlib.sha1(
            f"{company.name}|{title}|{company.careers_url or company.website}".encode("utf-8")
        ).hexdigest()[:12]
        jobs.append(Job(
            "Prospect", external_id, title, company.name, india_location(company.city),
            company.careers_url or company.website or "", "", description,
            ("Internship", "Software Engineering", "Java", "Spring Boot", "Backend"),
            benchmark, benchmark, False,
        ))
    return jobs
