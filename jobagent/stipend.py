import json
import re
from functools import lru_cache
from pathlib import Path

from .company import company_key
from .config import STIPEND_BENCHMARKS_PATH


MONTHLY_TERMS = re.compile(r"(per\s*month|monthly|/month|a\s*month|p\.?\s*m\.?)", re.IGNORECASE)
ANNUAL_TERMS = re.compile(r"(per\s*annum|per\s*year|annual|annually|yearly|/year|lpa|p\.?\s*a\.?)",
                          re.IGNORECASE)
CONTEXT = re.compile(r"(stipend|salary|compensation|package|pay)", re.IGNORECASE)
LOCATION_TOKENS = {"india", "bengaluru", "bangalore", "hyderabad", "pune", "mumbai", "chennai",
                   "gurugram", "noida", "delhi", "new", "greater"}
AMOUNT = r"(\d[\d,]*(?:\.\d+)?)"
UNIT = r"(k|thousand|lakh|lakhs|lac|lacs|lpa)"
PERIOD = r"(per\s*month|monthly|/month|a\s*month|p\.?\s*m\.?|per\s*annum|per\s*year|annual|annually|yearly|/year|p\.?\s*a\.?)"

COMPENSATION_HINTS = ("stipend", "salary", "compensation", "package", "pay", "₹", "rs", "inr",
                      "per month", "monthly", "/month", "per annum", "annual", "lpa", "ctc")

PATTERNS = [
    re.compile(rf"(?:stipend|salary|compensation|package|pay)[^\n.]{{0,70}}?"
               rf"(?:₹|rs\.?|inr)?\s*{AMOUNT}\s*{UNIT}?\s*{PERIOD}?", re.IGNORECASE),
    re.compile(rf"(?:₹|rs\.?|inr)\s*{AMOUNT}\s*{UNIT}?\s*{PERIOD}?", re.IGNORECASE),
    re.compile(rf"{AMOUNT}\s*{UNIT}\s*{PERIOD}?", re.IGNORECASE),
    re.compile(rf"{AMOUNT}\s*{PERIOD}", re.IGNORECASE),
]


def _amount(token):
    try:
        return float(str(token).replace(",", ""))
    except ValueError:
        return 0.0


def _monthly(amount, unit="", period=""):
    unit = (unit or "").lower()
    period = (period or "").lower()
    if "lpa" in unit or "lakh" in unit or "lac" in unit:
        amount *= 100000
    elif unit.startswith("k") or "thousand" in unit:
        amount *= 1000
    if "lpa" in unit or ANNUAL_TERMS.search(period):
        amount /= 12
    return round(amount)


def extract_monthly_stipend(text):
    text = str(text or "")
    if not any(hint in text.lower() for hint in COMPENSATION_HINTS):
        return None
    values = []
    for index, pattern in enumerate(PATTERNS):
        for match in pattern.finditer(text):
            amount = _amount(match.group(1))
            if amount <= 0:
                continue
            if index == 3:
                unit = ""
                period = match.group(2) or ""
            else:
                unit = match.group(2) or ""
                period = match.group(3) or ""
            if not unit and not period and not CONTEXT.search(text[max(0, match.start() - 40):match.start()]):
                continue
            value = _monthly(amount, unit, period)
            if 1000 <= value <= 1000000:
                values.append(value)
    return max(values) if values else None


def salary_monthly(job):
    values = [value for value in (job.salary_min, job.salary_max)
              if isinstance(value, (int, float)) and value > 0]
    if not values:
        return None
    value = max(values)
    return round(value / 12) if value > 100000 else round(value)


@lru_cache(maxsize=4096)
def job_stipend(job):
    explicit = salary_monthly(job)
    parsed = extract_monthly_stipend(f"{job.title}\n{job.description}\n{' '.join(job.tags)}")
    values = [value for value in (explicit, parsed) if value]
    return max(values) if values else None


@lru_cache(maxsize=8)
def load_benchmarks(path=STIPEND_BENCHMARKS_PATH):
    path = Path(path)
    if not path.exists():
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    raw = payload.get("companies", payload)
    benchmarks = {}
    for company, value in raw.items():
        try:
            amount = int(value)
        except (TypeError, ValueError):
            continue
        if amount > 0:
            benchmarks[company_key(company)] = amount
    return benchmarks


def benchmark_for(company, benchmarks=None):
    benchmarks = benchmarks if benchmarks is not None else load_benchmarks()
    key = company_key(company)
    if not key:
        return None
    if key in benchmarks:
        return benchmarks[key]
    tokens = set(key.split("-"))
    for name, value in benchmarks.items():
        candidate = set(name.split("-"))
        if not candidate:
            continue
        if tokens <= candidate and (candidate - tokens) <= LOCATION_TOKENS:
            return value
        if candidate <= tokens and (tokens - candidate) <= LOCATION_TOKENS:
            return value
    return None


def meets_stipend(job, minimum=25000, benchmarks=None):
    explicit = job_stipend(job)
    if explicit is not None:
        return {"eligible": explicit >= minimum, "monthly": explicit, "source": "job"}
    if minimum <= 0:
        return {"eligible": True, "monthly": None, "source": "disabled"}
    benchmark = benchmark_for(job.company, benchmarks)
    if benchmark is not None:
        return {"eligible": benchmark >= minimum, "monthly": benchmark, "source": "benchmark"}
    return {"eligible": False, "monthly": None, "source": "unknown"}
