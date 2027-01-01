import re
import time
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

from .config import CRAWL_DELAY_SECONDS, CRAWL_MAX_DEPTH, CRAWL_MAX_PAGES
from .fetch import FetchError, fetch_html, fetch_text
from .normalize import safe_url, strip_html

USER_AGENT = "JobAgent/1.0 (+public career crawler)"
JOB_HINT = re.compile(r"(job|opening|vacanc|hiring|position|apply|role|opportunit)", re.IGNORECASE)
ROLE_HINT = re.compile(r"(developer|engineer|intern|analyst|designer|manager|architect|"
                       r"consultant|trainee|scientist|specialist)", re.IGNORECASE)
CAREER_HINT = re.compile(r"career", re.IGNORECASE)
JOB_BLOCK = re.compile(r"(privacy|terms|login|signin|sign-in|cookie|blog|news|about|contact|faq|"
                       r"linkedin|facebook|twitter|instagram|youtube|mailto:|tel:)", re.IGNORECASE)
SOCIAL_HOSTS = {"linkedin.com", "facebook.com", "twitter.com", "x.com", "instagram.com",
                "youtube.com", "youtu.be", "github.com"}


class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self._href = None
        self._text = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() != "a":
            return
        values = dict(attrs)
        self._href = values.get("href", "")
        self._text = []

    def handle_data(self, data):
        if self._href is not None and data.strip():
            self._text.append(data.strip())

    def handle_endtag(self, tag):
        if tag.lower() == "a" and self._href is not None:
            self.links.append((self._href, " ".join(self._text).strip()))
            self._href = None
            self._text = []


@dataclass(frozen=True)
class Link:
    url: str
    text: str = ""

    @property
    def host(self):
        return urlparse(self.url).hostname or ""


def extract_links(html, base_url):
    parser = LinkParser()
    parser.feed(html or "")
    links, seen = [], set()
    for href, text in parser.links:
        url = safe_url(urljoin(base_url, href))
        if not url or url in seen:
            continue
        seen.add(url)
        links.append(Link(url, text))
    return links


def host_name(url):
    return (urlparse(url).hostname or "").lower()


def is_job_link(link):
    text = f"{link.url} {link.text}"
    if JOB_BLOCK.search(text):
        return False
    return bool(JOB_HINT.search(text) or ROLE_HINT.search(text))


def is_career_link(link):
    text = f"{link.url} {link.text}"
    return bool(CAREER_HINT.search(text)) and not bool(JOB_BLOCK.search(text))


def is_company_link(link, seed_host):
    if link.host == seed_host or not link.host:
        return False
    if any(link.host.endswith(social) for social in SOCIAL_HOSTS):
        return False
    if JOB_BLOCK.search(link.url):
        return False
    return bool(link.text)


class RobotsPolicy:
    def __init__(self, fetcher=fetch_text):
        self.fetcher = fetcher
        self.cache = {}

    def allowed(self, url):
        host = host_name(url)
        if not host:
            return False
        if host not in self.cache:
            try:
                text = self.fetcher(f"https://{host}/robots.txt", {host})
                parser = RobotFileParser()
                parser.parse(text.splitlines())
                self.cache[host] = parser
            except FetchError:
                self.cache[host] = None
        parser = self.cache[host]
        return parser.can_fetch(USER_AGENT, url) if parser else True


class PublicCrawler:
    def __init__(self, fetcher=fetch_html, robots=None, delay=CRAWL_DELAY_SECONDS):
        self.fetcher = fetcher
        self.robots = robots or RobotsPolicy()
        self.delay = delay

    def links(self, seeds, allowed_hosts=None, max_pages=CRAWL_MAX_PAGES,
              max_depth=CRAWL_MAX_DEPTH, follow=None):
        if isinstance(seeds, str):
            seeds = [seeds]
        hosts = set(allowed_hosts or (host_name(seed) for seed in seeds))
        queue = [(seed, 0) for seed in seeds]
        visited, found = set(), {}
        while queue and len(visited) < max_pages:
            url, depth = queue.pop(0)
            if url in visited or host_name(url) not in hosts:
                continue
            if not self.robots.allowed(url):
                visited.add(url)
                continue
            try:
                html, _ = self.fetcher(url, hosts)
            except FetchError:
                visited.add(url)
                continue
            visited.add(url)
            for link in extract_links(html, url):
                if link.host not in hosts:
                    continue
                found[link.url] = link
                if depth < max_depth and link.url not in visited and (follow is None or follow(link)):
                    queue.append((link.url, depth + 1))
            if self.delay:
                time.sleep(self.delay)
        return list(found.values())

    def job_links(self, seeds, allowed_hosts=None, max_pages=CRAWL_MAX_PAGES,
                  max_depth=CRAWL_MAX_DEPTH):
        links = self.links(seeds, allowed_hosts, max_pages, max_depth, follow=is_career_link)
        return [link for link in links if is_job_link(link)]

    def external_links(self, seed_url, max_pages=1):
        host = host_name(seed_url)
        if not host or not self.robots.allowed(seed_url):
            return []
        try:
            html, _ = self.fetcher(seed_url, {host})
        except FetchError:
            return []
        links = extract_links(html, seed_url)
        return [link for link in links if is_company_link(link, host)]

    def page_text(self, url, allowed_hosts=None):
        hosts = set(allowed_hosts or {host_name(url)})
        html, _ = self.fetcher(url, hosts)
        return strip_html(html)
