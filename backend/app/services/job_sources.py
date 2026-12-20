"""Job source adapters. Only documented public APIs are used; no scraping, no CAPTCHA bypass.
Each adapter returns normalized jobs; failures are reported per-source and never crash the search.
NOTE: field names follow each provider's public documentation. Verify against live responses
(see TEST_REPORT.md) and check each provider's current terms, quotas and attribution rules."""
import hashlib
import time
from datetime import UTC, datetime
from urllib.parse import urlparse

import httpx

from app.core.config import get_settings
from app.services.normalize import (
    apply_filters,
    dedupe_jobs,
    is_possibly_expired,
    paginate,
    parse_date,
    rank_jobs,
)
from app.services.source_parsers import parse_adzuna, parse_arbeitnow, parse_remotive

TIMEOUT = 15.0
CACHE_TTL = 3 * 3600
CACHE_MAX = 200
_cache: dict[str, tuple[float, list[dict]]] = {}

ATTRIBUTION = {
    "remotive": "Jobs via Remotive (remotive.com)",
    "arbeitnow": "Jobs via Arbeitnow (arbeitnow.com)",
    "adzuna": "Jobs via Adzuna (adzuna.com)",
}

ADZUNA_MAX_PAGES = 3
ARBEITNOW_MAX_PAGES = 3
ARBEITNOW_HOST = "www.arbeitnow.com"


def _purge_expired_cache(now: float | None = None) -> None:
    current = time.time() if now is None else now
    expired = [key for key, (cached_at, _) in _cache.items() if current - cached_at >= CACHE_TTL]
    for key in expired:
        _cache.pop(key, None)


def _cache_put(key: str, fetched_at: float, jobs: list[dict]) -> None:
    _purge_expired_cache(fetched_at)
    if len(_cache) >= CACHE_MAX:
        oldest = min(_cache, key=lambda existing: _cache[existing][0])
        _cache.pop(oldest, None)
    _cache[key] = (fetched_at, jobs)


def _provider_cache_key(
    name: str,
    q: str | None,
    location: str | None,
    job_type: str | None,
    work_mode: str | None,
    experience: str | None,
    company: str | None,
    skill: str | None,
    posted_within: int | None,
    exclude_expired: bool,
) -> str:
    parts = [
        name,
        (q or "").lower().strip(),
        (location or "").lower().strip(),
        job_type or "",
        work_mode or "",
        experience or "",
        (company or "").lower().strip(),
        (skill or "").lower().strip(),
        str(posted_within or ""),
        str(exclude_expired),
    ]
    if name == "adzuna":
        settings = get_settings()
        credential_fingerprint = hashlib.sha256(
            f"{settings.adzuna_app_id}:{settings.adzuna_app_key}".encode()
        ).hexdigest()[:16]
        parts.extend([settings.adzuna_country.lower(), credential_fingerprint])
    return "|".join(parts)


class PartialProviderResult(Exception):
    """Carries successful provider pages without being cached as a complete result."""

    def __init__(self, jobs: list[dict], error: str) -> None:
        super().__init__(error)
        self.jobs = jobs
        self.error = error


async def _get_json(url: str, params: dict) -> dict:
    async with httpx.AsyncClient(timeout=TIMEOUT, headers={"User-Agent": "My-Job-Pilot/1.0"}) as c:
        r = await c.get(url, params=params)
    if r.status_code == 429:
        raise RuntimeError("rate limit / quota reached")
    r.raise_for_status()
    return r.json()


async def fetch_remotive(q: str | None, **_) -> list[dict]:
    return parse_remotive(await _get_json("https://remotive.com/api/remote-jobs", {"search": q or "", "limit": 50}))


async def fetch_arbeitnow(q: str | None, **_) -> list[dict]:
    out: list[dict] = []
    next_url: str | None = "https://www.arbeitnow.com/api/job-board-api?page=1"
    seen: set[str] = set()

    for _ in range(ARBEITNOW_MAX_PAGES):
        if not next_url or next_url in seen or not _is_safe_arbeitnow_url(next_url):
            break
        seen.add(next_url)
        try:
            payload = await _get_json(next_url, {})
        except Exception as exc:
            if out:
                if isinstance(exc, RuntimeError):
                    detail = "Partial results; later page quota reached"
                else:
                    detail = "Partial results; later page unavailable"
                raise PartialProviderResult(out, detail) from exc
            raise
        try:
            if not isinstance(payload, dict):
                raise TypeError("malformed provider response")
            out.extend(parse_arbeitnow(payload))
            links = payload.get("links")
        except Exception as exc:
            if out:
                raise PartialProviderResult(out, "Partial results; later page unavailable") from exc
            raise
        next_url = links.get("next") if isinstance(links, dict) else None

    return out


def _is_safe_arbeitnow_url(url: str) -> bool:
    parsed = urlparse(url)
    return (
        parsed.scheme == "https"
        and parsed.hostname == ARBEITNOW_HOST
        and not parsed.username
        and not parsed.password
    )


async def fetch_adzuna(q: str | None, location: str | None = None, **_) -> list[dict]:
    s = get_settings()
    if not (s.adzuna_app_id and s.adzuna_app_key):
        raise LookupError("not configured (add ADZUNA_APP_ID and ADZUNA_APP_KEY)")
    out: list[dict] = []

    for page_number in range(1, ADZUNA_MAX_PAGES + 1):
        params = {"app_id": s.adzuna_app_id, "app_key": s.adzuna_app_key, "results_per_page": 50,
                  "what": q or "", "content-type": "application/json"}
        if location:
            params["where"] = location
        try:
            data = await _get_json(
                f"https://api.adzuna.com/v1/api/jobs/{s.adzuna_country}/search/{page_number}",
                params,
            )
        except Exception as exc:
            if page_number > 1 and out:
                if isinstance(exc, RuntimeError):
                    detail = "Partial results; later page quota reached"
                else:
                    detail = "Partial results; later page unavailable"
                raise PartialProviderResult(out, detail) from exc
            raise
        if not isinstance(data, dict):
            exc = ValueError("malformed provider response")
            if page_number > 1 and out:
                raise PartialProviderResult(out, "Partial results; later page unavailable") from exc
            raise exc
        try:
            data["_country"] = s.adzuna_country
            jobs = parse_adzuna(data)
            out.extend(jobs)

            results = data.get("results")
            if not isinstance(results, list) or not results or len(results) < 50:
                break
        except Exception as exc:
            if page_number > 1:
                raise PartialProviderResult(out, "Partial results; later page unavailable") from exc
            raise

    return out


SOURCES = {"adzuna": fetch_adzuna, "remotive": fetch_remotive, "arbeitnow": fetch_arbeitnow}


async def search_jobs(*, q=None, location=None, job_type=None, work_mode=None, experience=None,
                      company=None, skill=None, posted_within=None, page: int = 1, page_size: int = 20,
                      exclude_expired: bool = False, sources: list[str] | None = None) -> dict:
    jobs: list[dict] = []
    status: list[dict] = []
    _purge_expired_cache()
    for name in sources or list(SOURCES):
        fn = SOURCES.get(name)
        if not fn:
            continue
        key = _provider_cache_key(
            name, q, location, job_type, work_mode, experience, company, skill,
            posted_within, exclude_expired,
        )
        hit = _cache.get(key)
        try:
            if hit and time.time() - hit[0] < CACHE_TTL:
                fetched_at, got = hit
            else:
                got = await fn(q, location=location)
                fetched_at = time.time()
                _cache_put(key, fetched_at, got)
            checked = datetime.fromtimestamp(fetched_at, tz=UTC).isoformat()
            refreshed = []
            for job in got:
                refreshed_job = dict(job)
                refreshed_job["possibly_expired"] = is_possibly_expired(parse_date(job.get("posted_at")))
                refreshed.append({**refreshed_job, "last_checked": checked})
            jobs.extend(refreshed)
            status.append({"source": name, "ok": True, "count": len(got), "error": None,
                           "attribution": ATTRIBUTION[name]})
        except PartialProviderResult as e:
            checked = datetime.now(UTC).isoformat()
            refreshed = []
            for job in e.jobs:
                refreshed_job = dict(job)
                refreshed_job["possibly_expired"] = is_possibly_expired(parse_date(job.get("posted_at")))
                refreshed.append({**refreshed_job, "last_checked": checked})
            jobs.extend(refreshed)
            status.append({"source": name, "ok": False, "count": len(e.jobs), "error": e.error,
                           "attribution": ATTRIBUTION[name]})
        except LookupError as e:
            status.append({"source": name, "ok": False, "count": 0, "error": str(e), "attribution": None})
        except RuntimeError as e:
            status.append({"source": name, "ok": False, "count": 0, "error": f"Quota: {e}", "attribution": None})
        except Exception:  # noqa: BLE001 - isolate provider failures so other sources continue.
            status.append({"source": name, "ok": False, "count": 0,
                           "error": "Source temporarily unavailable", "attribution": None})
    filtered = apply_filters(dedupe_jobs(jobs), q=q, location=location, job_type=job_type, work_mode=work_mode,
                             experience=experience, company=company, skill=skill, posted_within=posted_within,
                             exclude_expired=exclude_expired)
    ranked = rank_jobs(filtered, q)
    p = paginate(ranked, page, page_size)
    return {"jobs": p["items"], "total": p["total"], "page": p["page"], "pages": p["pages"],
            "page_size": p["page_size"], "sources": status}
