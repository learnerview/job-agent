import argparse
import json
import time

from .agent import run_agent
from .company import Company
from .config import (ATS_BOARDS_PATH, COMPANY_REGISTRY_PATH, CONTACTS_PATH, DB_PATH,
                     MIN_MONTHLY_STIPEND, TARGETS_PATH)
from .contacts import discover_contacts, merge_contacts
from .discovery import build_discovery_service, harvest_ats_boards
from .fetch import fetch_json
from .match import rank_jobs
from .normalize import collect_jobs
from .outreach import (
    OutreachError,
    SmtpConfig,
    create_drafts,
    filter_jobs,
    load_contacts,
    load_targets,
    send_outreach,
    smtp_status,
    target_jobs,
)
from .profile import Profile
from .prospects import DEFAULT_PROSPECT_TITLE, build_prospects
from .registry import (discover_companies, discover_registry_jobs, import_ats_boards,
                       import_companies)
from .stipend import meets_stipend
from .store import JobStore


def main():
    parser = argparse.ArgumentParser(description="JobAgent: resume-driven application preparation")
    parser.add_argument("--db", default=str(DB_PATH))
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("refresh").set_defaults(command="refresh")
    listing = sub.add_parser("jobs")
    listing.add_argument("--role", default="ai")
    listing.add_argument("--min-score", type=float, default=0.4)
    listing.add_argument("--limit", type=int, default=20)
    prepare = sub.add_parser("prepare")
    prepare.add_argument("--job-key")
    prepare.add_argument("--description")
    prepare.add_argument("--role", default="ai")
    prepare.add_argument("--min-score", type=float, default=0.4)

    draft = sub.add_parser("outreach-draft")
    draft.add_argument("--role", default="sde")
    draft.add_argument("--location", default="India")
    draft.add_argument("--min-score", type=float, default=0.0)
    draft.add_argument("--min-stipend", type=int, default=MIN_MONTHLY_STIPEND)
    draft.add_argument("--limit", type=int, default=10)
    draft.add_argument("--job-key")
    draft.add_argument("--targets", default=str(TARGETS_PATH))
    draft.add_argument("--contacts", default=str(CONTACTS_PATH))
    draft.add_argument("--contact-email", default="")
    draft.add_argument("--from-jobs", action="store_true")
    draft.add_argument("--include-remote", action="store_true", default=True)
    draft.add_argument("--onsite-only", action="store_true")

    prospect = sub.add_parser("outreach-prospect")
    prospect.add_argument("--city", default="")
    prospect.add_argument("--limit", type=int, default=200)
    prospect.add_argument("--min-stipend", type=int, default=MIN_MONTHLY_STIPEND)
    prospect.add_argument("--title", default=DEFAULT_PROSPECT_TITLE)
    prospect.add_argument("--company", action="append", dest="companies")
    prospect.add_argument("--include-general", action="store_true")
    prospect.add_argument("--dry-run", action="store_true")

    outreach_list = sub.add_parser("outreach-list")
    outreach_list.add_argument("--status", default="")
    outreach_list.add_argument("--limit", type=int, default=50)
    outreach_list.add_argument("--json", action="store_true")

    outreach_show = sub.add_parser("outreach-show")
    outreach_show.add_argument("--id", type=int, required=True)

    outreach_send = sub.add_parser("outreach-send")
    outreach_send.add_argument("--id", type=int, action="append", dest="ids")
    outreach_send.add_argument("--all", action="store_true")
    outreach_send.add_argument("--send", action="store_true")
    outreach_send.add_argument("--limit", type=int, default=10)
    outreach_send.add_argument("--delay", type=float, default=3.0)
    outreach_send.add_argument("--min-stipend", type=int, default=MIN_MONTHLY_STIPEND)

    sub.add_parser("outreach-status")

    registry_import = sub.add_parser("registry-import")
    registry_import.add_argument("--path", default=str(COMPANY_REGISTRY_PATH))
    ats_import = sub.add_parser("ats-import")
    ats_import.add_argument("--path", default=str(ATS_BOARDS_PATH))
    ats_harvest = sub.add_parser("ats-harvest")
    ats_harvest.add_argument("--path", default=str(ATS_BOARDS_PATH))
    ats_harvest.add_argument("--limit", type=int, default=100)
    companies = sub.add_parser("companies")
    companies.add_argument("--city", default="")
    companies.add_argument("--limit", type=int, default=50)
    companies.add_argument("--json", action="store_true")
    registry_crawl = sub.add_parser("registry-crawl")
    registry_crawl.add_argument("--city", default="")
    registry_crawl.add_argument("--limit", type=int, default=50)
    registry_crawl.add_argument("--max-pages", type=int, default=6)
    registry_crawl.add_argument("--min-stipend", type=int, default=MIN_MONTHLY_STIPEND)
    registry_crawl.add_argument("--company", action="append", dest="companies")
    registry_discover = sub.add_parser("registry-discover")
    registry_discover.add_argument("--seed-url", action="append", dest="seed_urls", required=True)
    registry_discover.add_argument("--city", default="")
    contacts_discover = sub.add_parser("contacts-discover")
    contacts_discover.add_argument("--city", default="")
    contacts_discover.add_argument("--limit", type=int, default=25)
    contacts_discover.add_argument("--min-stipend", type=int, default=MIN_MONTHLY_STIPEND)
    contacts_discover.add_argument("--min-contact-score", type=int, default=2)
    contacts_discover.add_argument("--company", action="append", dest="companies")
    contacts_discover.add_argument("--source", default="")
    contacts_discover.add_argument("--workers", type=int, default=1)
    contacts_discover.add_argument("--dry-run", action="store_true")
    discover = sub.add_parser("discover")
    discover.add_argument("--city", default="")
    discover.add_argument("--cities", default="")
    discover.add_argument("--role", default="intern")
    discover.add_argument("--limit", type=int, default=100)
    discover.add_argument("--no-api", action="store_true")
    discover.add_argument("--no-ats", action="store_true")
    discover.add_argument("--crawl", action="store_true")
    discover.add_argument("--no-adzuna", action="store_true")
    discover.add_argument("--dry-run", action="store_true")
    company_sends = sub.add_parser("company-sends")
    company_sends.add_argument("--limit", type=int, default=50)
    company_sends.add_argument("--json", action="store_true")

    args = parser.parse_args()
    store = JobStore(args.db)
    profile = Profile.load()

    if args.command == "refresh":
        jobs = collect_jobs(fetch_json)
        print({"saved": store.save_jobs(jobs), "total": store.count()})
    elif args.command == "jobs":
        ranked = rank_jobs(store.all_jobs(), args.role, profile.skills(), args.min_score,
                           args.limit, profile=profile)
        for item in ranked:
            print(f"{item['score']:.2f}  {item['job'].title} | {item['job'].company} | gaps: {', '.join(item['missing']) or '-'}")
        print({"matches": len(ranked)})
    elif args.command == "prepare":
        result = run_agent(profile, store, job_key=args.job_key, role=args.role,
                           min_score=args.min_score, description=args.description)
        for step in result["steps"]:
            print(f"{step['step']}: {step['detail']}")
        print(result["packet"])
    elif args.command == "outreach-prospect":
        companies = [Company.from_dict(row) for row in store.all_companies(args.city, args.limit)]
        wanted = [name.lower() for name in (args.companies or []) if name]
        if wanted:
            companies = [company for company in companies
                         if any(name in company.name.lower() for name in wanted)]
        jobs = build_prospects(companies, load_contacts(), min_stipend=args.min_stipend,
                               title=args.title, hr_only=not args.include_general)
        saved = 0 if args.dry_run else store.save_jobs(jobs)
        print(json.dumps({"prospects": len(jobs), "saved": saved, "dry_run": args.dry_run,
                          "companies": [job.company for job in jobs]}, indent=2))
    elif args.command == "outreach-draft":
        run_draft(args, store, profile)
    elif args.command == "outreach-list":
        entries = store.outreach_entries(args.status or None, args.limit)
        if args.json:
            print(json.dumps(entries, indent=2))
        else:
            for entry in entries:
                print(f"{entry['id']:>3}  {entry['status']:<7}  {entry['company']} | "
                      f"{entry['contact_email']} | {entry['subject']}")
            print({"entries": len(entries)})
    elif args.command == "outreach-show":
        entry = store.find_outreach(args.id)
        if not entry:
            raise SystemExit(f"No outreach draft with id {args.id}")
        print(f"ID: {entry['id']}\nTo: {entry['contact_email']}\nCompany: {entry['company']}\n"
              f"Role: {entry['job_title']}\nStatus: {entry['status']}\nSubject: {entry['subject']}\n")
        print(entry["body"])
    elif args.command == "outreach-send":
        run_send(args, store)
    elif args.command == "outreach-status":
        print(json.dumps({"smtp": smtp_status(), "drafts": store.outreach_count("draft"),
                          "sent": store.outreach_count("sent"),
                          "failed": store.outreach_count("failed"),
                          "skipped": store.outreach_count("skipped"),
                          "companies": store.company_count(),
                          "company_sends": len(store.company_sends(1000))}, indent=2))
    elif args.command == "registry-import":
        saved, parsed = import_companies(store, args.path)
        print({"parsed": parsed, "saved": saved, "path": args.path})
    elif args.command == "companies":
        rows = store.all_companies(args.city or None, args.limit)
        if args.json:
            print(json.dumps(rows, indent=2))
        else:
            for row in rows:
                print(f"{row['name']} | {row['city'] or '-'} | "
                      f"{row['careers_url'] or row['website'] or '-'} | {row['ats'] or '-'}")
            print({"companies": len(rows)})
    elif args.command == "ats-import":
        print(json.dumps(import_ats_boards(store, args.path), indent=2))
    elif args.command == "ats-harvest":
        print(json.dumps(harvest_ats_boards(store, args.path, args.limit), indent=2))
    elif args.command == "registry-crawl":
        result = discover_registry_jobs(store, city=args.city, limit=args.limit,
                                        max_pages=args.max_pages, names=args.companies,
                                        min_stipend=args.min_stipend)
        print(json.dumps({"updated": result["updated"], "saved_jobs": result["saved_jobs"],
                          "errors": result["errors"]}, indent=2))
    elif args.command == "registry-discover":
        result = discover_companies(store, args.seed_urls, city=args.city)
        print(json.dumps({"saved": result["saved"],
                          "companies": [company["name"] for company in result["companies"]],
                          "errors": result["errors"]}, indent=2))
    elif args.command == "contacts-discover":
        result = discover_contacts(store, city=args.city, limit=args.limit,
                                   min_stipend=args.min_stipend,
                                   min_score=args.min_contact_score, names=args.companies,
                                   source=args.source, workers=args.workers)
        added = 0 if args.dry_run else merge_contacts(CONTACTS_PATH, result["found"])
        print(json.dumps({"found": len(result["found"]), "added": added,
                          "contacts": result["found"], "skipped": result["skipped"],
                          "errors": result["errors"]}, indent=2))
    elif args.command == "discover":
        run_discover(args, store)
    elif args.command == "company-sends":
        rows = store.company_sends(args.limit)
        if args.json:
            print(json.dumps(rows, indent=2))
        else:
            for row in rows:
                print(f"{row['last_sent_at']}  {row['name']} | {row['contact_email']} | sends={row['send_count']}")
            print({"company_sends": len(rows)})


def run_discover(args, store):
    cities = [city.strip() for city in (args.cities or args.city).split(",") if city.strip()] or [""]
    jobs, stats, errors, seen = [], [], [], set()
    for city in cities:
        service = build_discovery_service(
            store, city=city, limit=args.limit, role=args.role,
            include_api=not args.no_api, include_ats=not args.no_ats,
            include_crawl=args.crawl, include_adzuna=not args.no_adzuna,
        )
        result = service.discover()
        stats.extend([{**entry, "city": city or "all"} for entry in result["stats"]])
        errors.extend([{**entry, "city": city or "all"} for entry in result["errors"]])
        for job in result["jobs"]:
            if job.key in seen:
                continue
            seen.add(job.key)
            jobs.append(job)
    saved = 0 if args.dry_run else store.save_jobs(jobs)
    print(json.dumps({"jobs": len(jobs), "saved": saved, "dry_run": args.dry_run,
                      "stats": stats, "errors": errors}, indent=2))


def run_draft(args, store, profile):
    if args.from_jobs:
        jobs = store.all_jobs()
        targets = {}
    else:
        targets_list = load_targets(args.targets)
        jobs, targets = target_jobs(targets_list)
        store.save_jobs(jobs)
    include_remote = args.include_remote and not args.onsite_only
    jobs = filter_jobs(jobs, args.location, onsite_only=not include_remote,
                       allow_remote_elsewhere=include_remote)
    if args.job_key:
        jobs = [job for job in jobs if job.key == args.job_key]
        if not jobs:
            raise SystemExit(f"No job matching key {args.job_key}")
    ranked = rank_jobs(jobs, args.role, profile.skills(), args.min_score, args.limit,
                       profile=profile)
    selected = [item["job"] for item in ranked]
    if not selected:
        print({"drafts": [], "skipped": [], "message": "No matching jobs"})
        return
    try:
        result = create_drafts(profile, store, selected, load_contacts(args.contacts),
                               targets, args.contact_email, min_stipend=args.min_stipend)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    for draft in result["drafts"]:
        print(f"{draft['id']:>3}  {draft['company']} | {draft['contact_email']} | {draft['subject']}")
    for skip in result["skipped"]:
        print(f"skip  {skip['company']} | {skip['title']} | {skip['reason']}")
    print({"drafts": len(result["drafts"]), "skipped": len(result["skipped"])})


def run_send(args, store):
    if not args.ids and not args.all:
        raise SystemExit("Use --id ID (repeatable) or --all")
    if args.ids:
        entries = [entry for entry in (store.find_outreach(outreach_id) for outreach_id in args.ids)
                   if entry]
        missing = set(args.ids) - {entry["id"] for entry in entries}
        if missing:
            raise SystemExit(f"Unknown outreach ids: {', '.join(map(str, sorted(missing)))}")
    else:
        entries = store.outreach_entries("draft", args.limit)
    config = SmtpConfig.from_env(dry_run=not args.send)
    if args.send and not config.configured:
        raise SystemExit("SMTP is not configured. Add SMTP_HOST and SMTP_FROM/SMTP_USER to job-agent/.env")
    if not entries:
        print({"message": "No outreach drafts selected"})
        return
    for index, entry in enumerate(entries):
        if entry["status"] == "sent":
            print(f"{entry['id']}  skipped already sent")
            continue
        if store.company_already_contacted(entry["company"]):
            store.mark_outreach_skipped(entry["id"], "company already contacted")
            print(f"{entry['id']}  skipped company already contacted")
            continue
        job = store.find_job(entry["job_key"])
        if not job:
            store.mark_outreach_skipped(entry["id"], "job missing for stipend check")
            print(f"{entry['id']}  skipped job missing for stipend check")
            continue
        stipend = meets_stipend(job, args.min_stipend)
        if not stipend["eligible"]:
            reason = ("stipend below threshold" if stipend["monthly"] is not None
                      else "stipend unknown or below threshold")
            store.mark_outreach_skipped(entry["id"], reason)
            print(f"{entry['id']}  skipped {reason}")
            continue
        try:
            result = send_outreach(entry, config=config)
        except OutreachError as exc:
            store.mark_outreach_failed(entry["id"], exc)
            print(f"{entry['id']}  failed | {exc}")
            continue
        if result["status"] == "sent":
            store.mark_outreach_sent(entry["id"])
        print(f"{entry['id']}  {result['status']} | {result['to']} | {result['subject']}")
        if args.send and index < len(entries) - 1 and args.delay > 0:
            time.sleep(args.delay)


if __name__ == "__main__":
    main()
