import json
from urllib.parse import quote

from .config import RESEARCH_HOSTS
from .fetch import FetchError, fetch_text


def company_research(company, title):
    url = "https://en.wikipedia.org/api/rest_v1/page/summary/" + quote(company.replace(" ", "_"))
    try:
        payload = json.loads(fetch_text(url, RESEARCH_HOSTS))
        summary = payload.get("extract", "")
        return {"company": company, "role": title, "summary": summary[:900],
                "source": payload.get("content_urls", {}).get("desktop", {}).get("page", url)}
    except (FetchError, ValueError, KeyError):
        return {"company": company, "role": title,
                "summary": f"Public summary unavailable for {company}; role: {title}.", "source": ""}
