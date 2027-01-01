from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class Job:
    source: str
    external_id: str
    title: str
    company: str
    location: str
    url: str
    posted_at: str
    description: str
    tags: tuple[str, ...] = field(default_factory=tuple)
    salary_min: Optional[float] = None
    salary_max: Optional[float] = None
    remote: bool = False
    first_seen_at: str = ""
    last_seen_at: str = ""
    status: str = "open"
    repost_count: int = 0

    @property
    def key(self):
        return f"{self.source}:{self.external_id}"
