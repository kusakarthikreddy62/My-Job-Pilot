"""Check whether a job link still responds. Includes SSRF protection (no private/internal addresses)."""
import ipaddress
import socket
from urllib.parse import urlparse

import httpx


def is_safe_url_syntax(url: str) -> bool:
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        return False
    if p.username or p.password:
        return False
    if any(char.isspace() or ord(char) < 32 for char in url):
        return False
    try:
        port = p.port
    except ValueError:
        return False
    if port is not None and not (1 <= port <= 65535):
        return False

    host = p.hostname.rstrip(".").lower()
    if not host or host == "localhost" or host.endswith(".localhost"):
        return False

    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        if len(host) > 253:
            return False
        labels = host.split(".")
        if any(not label or len(label) > 63 for label in labels):
            return False
        if any(not label.replace("-", "").isalnum() for label in labels):
            return False
        return not (labels[0].startswith("-") or labels[-1].endswith("-"))

    return not (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_reserved
        or ip.is_multicast
        or ip.is_unspecified
    )


def is_safe_public_url(url: str) -> bool:
    if not is_safe_url_syntax(url):
        return False
    p = urlparse(url)
    try:
        infos = socket.getaddrinfo(p.hostname, p.port or (443 if p.scheme == "https" else 80))
    except socket.gaierror:
        return False
    if not infos:
        return False
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        ):
            return False
    return True


async def check_link(url: str) -> dict:
    if not is_safe_public_url(url):
        return {"status": "unknown", "detail": "Link could not be checked."}
    try:
        async with httpx.AsyncClient(timeout=8, follow_redirects=False, headers={"User-Agent": "My-Job-Pilot/1.0"}) as c:
            r = await c.get(url)
            hops = 0
            visited = {str(r.url) if hasattr(r, "url") else url}
            while r.is_redirect and hops < 3:
                nxt = str(r.next_request.url) if r.next_request else None
                if not nxt or not is_safe_public_url(nxt):
                    return {"status": "unknown", "detail": "The link redirects to an unsafe destination."}
                if nxt in visited:
                    return {"status": "unknown", "detail": "The link contains a redirect loop."}
                visited.add(nxt)
                r = await c.get(nxt)
                hops += 1
            if r.is_redirect:
                return {"status": "unknown", "detail": "The link exceeded the redirect limit."}
    except httpx.TimeoutException:
        return {"status": "unknown", "detail": "The site timed out."}
    except httpx.HTTPError:
        return {"status": "unknown", "detail": "The site did not respond."}
    if r.status_code in (404, 410):
        return {"status": "expired", "detail": "The page no longer exists (listing likely removed)."}
    if r.status_code < 400:
        return {"status": "ok", "detail": "The link responds."}
    return {"status": "unknown", "detail": f"The site returned status {r.status_code}; it may block automated checks."}
