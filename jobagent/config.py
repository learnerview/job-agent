import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {
    "RemoteOK": "https://remoteok.com/api",
    "Arbeitnow": "https://www.arbeitnow.com/api/job-board-api",
}
API_HOSTS = {"remoteok.com", "www.remoteok.com", "arbeitnow.com", "www.arbeitnow.com"}
RESEARCH_HOSTS = {"en.wikipedia.org"}
TIMEOUT_SECONDS = 20
API_MAX_BYTES = 3_000_000
PAGE_MAX_BYTES = 1_500_000
UPLOAD_MAX_BYTES = 5_000_000
MAX_REDIRECTS = 3
MAX_TEXT_LENGTH = 5000
DB_PATH = ROOT / "artifacts" / "agent.sqlite3"
PACKETS_DIR = ROOT / "artifacts" / "packets"
PROFILE_PATH = ROOT / "profile" / "profile.json"
CONTACTS_PATH = ROOT / "profile" / "outreach_contacts.json"
TARGETS_PATH = ROOT / "profile" / "outreach_targets.json"
COMPANY_REGISTRY_PATH = ROOT / "profile" / "company_registry.json"
ATS_BOARDS_PATH = ROOT / "artifacts" / "ats_boards.csv"
STIPEND_BENCHMARKS_PATH = ROOT / "profile" / "stipend_benchmarks.json"
MIN_MONTHLY_STIPEND = 25000
NON_POSTING_SOURCES = {"Prospect", "Target"}
CRAWL_MAX_PAGES = 12
CRAWL_MAX_DEPTH = 2
CONTACT_MAX_PAGES = 4
CRAWL_DELAY_SECONDS = 0.4
CRAWL_MAX_JOBS_PER_COMPANY = 20
RESUME_PDF_PATH = ROOT / "profile" / "resume.pdf"
ENV_PATH = ROOT / ".env"
SMTP_TIMEOUT_SECONDS = 30
GROQ_MODEL = "llama-3.1-8b-instant"
VISION_MODEL = "meta-llama/llama-4-scout-17b-16e-instruct"


def groq_enabled():
    opt_in = os.getenv("JOBAGENT_USE_GROQ", "").strip().lower() in {"1", "true", "yes", "on"}
    return opt_in and bool(os.getenv("GROQ_API_KEY", "").strip())
