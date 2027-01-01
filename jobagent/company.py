import re
from dataclasses import asdict, dataclass, field

LEGAL_SUFFIXES = {
    "pvt", "pvtltd", "private", "limited", "ltd", "llp", "inc", "incorporated",
    "corp", "corporation", "company", "co", "technologies", "technology", "tech",
    "solutions", "solution", "services", "service", "systems", "system", "labs",
    "laboratories", "software", "infotech", "consulting", "consultancy", "group",
}


def normalize_company_name(name):
    text = str(name or "").lower().replace("&", " and ")
    text = re.sub(r"[^a-z0-9]+", " ", text)
    tokens = [token for token in text.split() if token and token not in LEGAL_SUFFIXES]
    return " ".join(tokens) or " ".join(text.split())


def company_key(name):
    return re.sub(r"[^a-z0-9]+", "-", normalize_company_name(name)).strip("-")


def india_location(city):
    text = str(city or "").strip()
    if not text:
        return "India"
    if "india" in text.lower():
        return text
    return f"{text}, India"


@dataclass
class Company:
    name: str
    website: str = ""
    careers_url: str = ""
    city: str = ""
    state: str = ""
    country: str = "India"
    ats: str = ""
    ats_token: str = ""
    source: str = "seed"
    notes: str = ""
    tags: tuple[str, ...] = field(default_factory=tuple)

    @property
    def key(self):
        return company_key(self.name)

    def as_dict(self):
        payload = asdict(self)
        payload["key"] = self.key
        return payload

    @classmethod
    def from_dict(cls, data):
        return cls(
            name=str(data.get("name", "")).strip(),
            website=str(data.get("website", "")).strip(),
            careers_url=str(data.get("careers_url", "")).strip(),
            city=str(data.get("city", "")).strip(),
            state=str(data.get("state", "")).strip(),
            country=str(data.get("country", "India")).strip(),
            ats=str(data.get("ats", "")).strip().lower(),
            ats_token=str(data.get("ats_token", "")).strip(),
            source=str(data.get("source", "seed")).strip(),
            notes=str(data.get("notes", "")).strip(),
            tags=tuple(str(tag) for tag in data.get("tags", [])),
        )
