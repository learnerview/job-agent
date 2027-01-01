import ipaddress
import json
import socket
from urllib.error import HTTPError
from urllib.parse import urljoin, urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .config import API_HOSTS, API_MAX_BYTES, MAX_REDIRECTS, PAGE_MAX_BYTES, TIMEOUT_SECONDS


class FetchError(RuntimeError):
    pass


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_OPENER = build_opener(_NoRedirect)


def _validate(url, hosts=None):
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise FetchError("Only HTTPS URLs are accepted")
    if hosts and parsed.hostname not in hosts:
        raise FetchError("Host is not allowlisted")
    try:
        addresses = socket.getaddrinfo(parsed.hostname, 443, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise FetchError(f"Host could not be resolved: {exc}") from exc
    for address in addresses:
        ip = ipaddress.ip_address(address[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified:
            raise FetchError("Private or reserved addresses are blocked")
    return parsed


def _read(url, max_bytes):
    request = Request(url, headers={"User-Agent": "JobAgent/1.0 (+portfolio demo)", "Accept": "*/*"})
    try:
        with _OPENER.open(request, timeout=TIMEOUT_SECONDS) as response:
            payload = response.read(max_bytes + 1)
            if len(payload) > max_bytes:
                raise FetchError("Response too large")
            return response.status, response.headers, payload
    except HTTPError as exc:
        payload = exc.read(max_bytes + 1)
        if len(payload) > max_bytes:
            raise FetchError("Response too large") from exc
        return exc.code, exc.headers, payload
    except OSError as exc:
        raise FetchError(f"Could not fetch URL: {exc}") from exc


def fetch_json(url, hosts=None):
    _validate(url, hosts or API_HOSTS)
    status, _, payload = _read(url, API_MAX_BYTES)
    if status >= 400:
        raise FetchError(f"Job API returned HTTP {status}")
    try:
        return json.loads(payload.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise FetchError("Job API returned invalid JSON") from exc


def fetch_text(url, hosts=None):
    _validate(url, hosts)
    status, _, payload = _read(url, PAGE_MAX_BYTES)
    if status >= 400:
        raise FetchError(f"Page returned HTTP {status}")
    return payload.decode("utf-8", errors="replace")


def fetch_html(url, hosts=None):
    current = url
    for _ in range(MAX_REDIRECTS + 1):
        parsed = _validate(current, hosts)
        status, headers, payload = _read(current, PAGE_MAX_BYTES)
        if status in (301, 302, 303, 307, 308) and headers.get("Location"):
            current = urljoin(current, headers["Location"])
            continue
        if status >= 400:
            raise FetchError(f"Page returned HTTP {status}")
        return payload.decode("utf-8", errors="replace"), parsed.hostname
    raise FetchError("Too many redirects")
