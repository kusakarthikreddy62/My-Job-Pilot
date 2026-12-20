
"""Pure helpers for normalizing, filtering, ranking and de-duplicating jobs.
Missing information stays None. Nothing is invented.
"""

import hashlib
import html
import re
from datetime import UTC, datetime, timedelta
from urllib.parse import urldefrag, urlsplit, urlunsplit

from app.services.link_check import is_safe_url_syntax
from app.services.skills import extract_skills

STALE_AFTER_DAYS = 60

ROLE_ALIASES = {
    "python developer": (
        "python engineer",
        "python programmer",
        "backend python developer",
        "junior python developer",
    ),
    "python engineer": (
        "python developer",
        "python programmer",
    ),
    "java developer": (
        "java engineer",
        "java programmer",
    ),
    "frontend developer": (
        "front end developer",
        "frontend engineer",
        "react developer",
    ),
    "backend developer": (
        "back end developer",
        "backend engineer",
    ),
    "full stack developer": (
        "fullstack developer",
        "full stack engineer",
    ),
    "software developer": (
        "software engineer",
        "application developer",
    ),
    "ai engineer": (
        "machine learning engineer",
        "ml engineer",
    ),
}


def strip_html(text: str | None) -> str:
    if not text:
        return ""

    text = re.sub(
        r"<(script|style)[^>]*>.*?</\1>",
        " ",
        text,
        flags=re.DOTALL | re.IGNORECASE,
    )
    text = re.sub(
        r"<br\s*/?>|</p>|</li>",
        "\n",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)

    return re.sub(
        r"[ \t]+",
        " ",
        re.sub(r"\n\s*\n+", "\n\n", text),
    ).strip()


def _norm(s: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


HYDERABAD_ALIASES = (
    "hyderabad",
    "secunderabad",
    "hitec city",
    "hitex city",
    "gachibowli",
    "madhapur",
)


def normalize_location(location: str | None) -> str:
    """Normalize location text for safe, deterministic matching."""
    return _norm(location)


def location_matches(location: str | None, query: str | None) -> bool:
    """Match a location query without inferring missing country or city data."""
    location_text = normalize_location(location)
    query_text = normalize_location(query)
    if not location_text or not query_text:
        return False

    if query_text == "india" or query_text.endswith(" india"):
        return (
            " india" in f" {location_text}"
            or re.search(r"\b(telangana|maharashtra|karnataka|tamil nadu|kerala|delhi)\b", location_text)
            is not None
        )

    if "hyderabad" in query_text:
        for alias in HYDERABAD_ALIASES:
            if alias in location_text:
                return True
        return False

    if "secunderabad" in query_text:
        return "secunderabad" in location_text or "hyderabad" in location_text

    return query_text in location_text


def remote_location_eligibility(location: str | None) -> str:
    """Return evidence-based remote eligibility: worldwide, india, excluded, or ambiguous."""
    text = normalize_location(location)
    if not text:
        return "ambiguous"
    if re.search(r"\b(worldwide|global|globally|anywhere)\b", text):
        return "worldwide"
    if re.search(r"\bindia\b", text):
        return "india"

    explicit_geography = re.search(
        r"\b(united states|usa|canada|europe|uk|united kingdom|africa|asia|apac|"
        r"middle east|western asia|latin america|latam|australia|germany|france|"
        r"netherlands|switzerland|sweden|singapore)\b",
        text,
    )
    if explicit_geography:
        return "excluded"
    return "ambiguous"


def canonical_location(location: str | None) -> str:
    text = normalize_location(location)
    if not text:
        return ""
    if any(alias in text for alias in HYDERABAD_ALIASES):
        return "hyderabad india"
    return text


def canonical_job_url(url: str | None) -> str:
    if not url:
        return ""
    try:
        clean, _ = urldefrag(str(url).strip())
        parts = urlsplit(clean)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            return ""
        host = parts.hostname.lower().rstrip(".")
        port = f":{parts.port}" if parts.port not in (None, 80, 443) else ""
        return urlunsplit((parts.scheme.lower(), f"{host}{port}", parts.path.rstrip("/") or "/", "", ""))
    except (TypeError, ValueError):
        return ""


def dedupe_key(title: str, company: str, location: str | None, url: str | None = None) -> str:
    identity = "|".join((
        _norm(title),
        _norm(company),
        canonical_location(location),
        canonical_job_url(url),
    ))
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()[:64]


def detect_work_mode(
    text: str,
    remote_flag: bool | None = None,
) -> str | None:
    t = text.lower()

    if remote_flag:
        return "remote"

    if "hybrid" in t:
        return "hybrid"

    if "remote" in t or "work from home" in t:
        return "remote"

    return None


def detect_job_type(
    title: str,
    raw_type: str | None = None,
) -> str | None:
    blob = f"{title} {raw_type or ''}".lower()

    if "intern" in blob or "trainee" in blob:
        return "internship"

    if "part" in blob and "time" in blob:
        return "part_time"

    if "contract" in blob or "freelance" in blob:
        return "contract"

    if "full" in blob and "time" in blob:
        return "full_time"

    return None


def detect_experience(
    title: str,
    description: str,
) -> str | None:
    blob = f"{title} {description[:1500]}".lower()

    if re.search(
        r"\b(fresher|freshers|entry[- ]level|graduate|intern|trainee|junior)\b",
        blob,
    ):
        return "fresher"

    match = re.search(
        r"(\d{1,2})\s*(?:\+|-|to)?\s*(?:\d{1,2})?\s*(?:years|yrs)",
        blob,
    )

    if match:
        return "experienced" if int(match.group(1)) >= 2 else "fresher"

    if re.search(
        r"\b(senior|lead|principal|manager|architect)\b",
        blob,
    ):
        return "experienced"

    return None


def format_salary(
    lo: float | None,
    hi: float | None,
    currency: str | None,
) -> str | None:
    if not lo and not hi:
        return None

    cur = currency or ""

    if lo and hi and lo != hi:
        return f"{cur} {lo:,.0f} – {hi:,.0f}".strip()

    return f"{cur} {(lo or hi):,.0f}".strip()


def parse_date(value) -> datetime | None:
    if value is None or value == "":
        return None

    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value, tz=UTC)

        text = str(value).strip()
        if not text:
            return None
        if text.endswith(("Z", "z")):
            text = f"{text[:-1]}+00:00"

        dt = datetime.fromisoformat(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.astimezone(UTC)

    except (ValueError, OSError, OverflowError):
        return None


def build_job(
    *,
    source,
    external_id,
    title,
    company,
    location,
    url,
    description,
    posted,
    salary_text=None,
    raw_type=None,
    remote_flag=None,
    tags=None,
) -> dict | None:
    """Return a normalized job or None if essential fields are missing."""

    title = (title or "").strip()
    company = (company or "").strip()
    url = (url or "").strip()

    if not (title and company and is_safe_url_syntax(url)):
        return None

    desc = strip_html(description)
    posted_dt = parse_date(posted)

    skills = extract_skills(
        f"{title} {desc} {' '.join(tags or [])}"
    )

    return {
        "id": f"{source}:{external_id}",
        "source": source,
        "title": title,
        "company": company,
        "location": (location or "").strip() or None,
        "work_mode": detect_work_mode(
            f"{title} {location or ''} {desc[:800]}",
            remote_flag,
        ),
        "job_type": detect_job_type(title, raw_type),
        "experience": detect_experience(title, desc),
        "salary_text": salary_text,
        "skills": skills,
        "posted_at": posted_dt.isoformat(timespec="seconds").replace("+00:00", "Z") if posted_dt else None,
        "url": url,
        "description": desc,
        "possibly_expired": is_possibly_expired(posted_dt),
        "dedupe_key": dedupe_key(title, company, location, url),
    }


def is_possibly_expired(
    posted: datetime | None,
    now: datetime | None = None,
) -> bool:
    if posted is None:
        return False

    return (
        (now or datetime.now(UTC)) - posted
        > timedelta(days=STALE_AFTER_DAYS)
    )


def paginate(items: list, page: int, page_size: int) -> dict:
    if page_size < 1:
        raise ValueError("page_size must be at least 1")

    pages = max(1, -(-len(items) // page_size))
    page = min(max(1, page), pages)
    start = (page - 1) * page_size

    return {
        "items": items[start:start + page_size],
        "total": len(items),
        "page": page,
        "pages": pages,
        "page_size": page_size,
    }


def dedupe_jobs(jobs: list[dict]) -> list[dict]:
    """Keep one listing per dedupe key and record other sources."""

    seen: dict[str, dict] = {}

    for job in jobs:
        key = job["dedupe_key"]

        if key in seen:
            existing = seen[key]
            existing.setdefault("also_listed_on", [])

            if (
                job["source"] != existing["source"]
                and job["source"] not in existing["also_listed_on"]
            ):
                existing["also_listed_on"].append(job["source"])

            continue

        seen[key] = dict(job)

    return list(seen.values())


def _query_terms(query: str) -> list[str]:
    """Split a query into normalized search terms."""

    return _norm(query).split()


def _relevance_score(job: dict, query: str) -> int:
    """Give stronger scores to jobs with relevant titles."""

    normalized_query = _norm(query)

    if not normalized_query:
        return 0

    title = _norm(job.get("title"))
    company = _norm(job.get("company"))
    skills = _norm(" ".join(job.get("skills") or []))
    description = _norm(
        (job.get("description") or "")[:1200]
    )

    combined = f"{title} {company} {skills} {description}"
    terms = _query_terms(query)

    score = 0

    if normalized_query in title:
        score = 100

    elif all(term in title for term in terms):
        score = 70

    elif all(term in combined for term in terms):
        score = 35

    for alias in ROLE_ALIASES.get(normalized_query, ()):
        alias_normalized = _norm(alias)

        if alias_normalized in title:
            score = max(score, 65)

        elif alias_normalized in combined:
            score = max(score, 30)

    return score


def rank_jobs(
    jobs: list[dict],
    query: str | None = None,
) -> list[dict]:
    """Rank jobs by keyword relevance and then posting date."""

    if not query:
        return sorted(
            jobs,
            key=lambda job: (
                parse_date(job.get("posted_at")) is not None,
                parse_date(job.get("posted_at")) or datetime.min.replace(tzinfo=UTC),
            ),
            reverse=True,
        )

    return sorted(
        jobs,
        key=lambda job: (
            _relevance_score(job, query),
            parse_date(job.get("posted_at")) is not None,
            parse_date(job.get("posted_at")) or datetime.min.replace(tzinfo=UTC),
        ),
        reverse=True,
    )


def apply_filters(
    jobs: list[dict],
    *,
    q=None,
    location=None,
    job_type=None,
    work_mode=None,
    experience=None,
    company=None,
    skill=None,
    posted_within=None,
    exclude_expired=False,
    now: datetime | None = None,
) -> list[dict]:
    cutoff = (
        (now or datetime.now(UTC))
        - timedelta(days=posted_within)
        if posted_within
        else None
    )

    def keep(job: dict) -> bool:
        if q and _relevance_score(job, q) == 0:
            return False

        if exclude_expired and job.get("possibly_expired"):
            return False

        if (
            company
            and company.lower() not in job["company"].lower()
        ):
            return False

        if location:
            if job["work_mode"] == "remote":
                query_text = normalize_location(location)
                if query_text == "india" or query_text.endswith(" india"):
                    eligibility = remote_location_eligibility(job["location"])
                    if eligibility == "excluded":
                        return False
                elif "hyderabad" in query_text or "secunderabad" in query_text:
                    if not location_matches(job["location"], location):
                        return False
                elif not location_matches(job["location"], location):
                    eligibility = remote_location_eligibility(job["location"])
                    if eligibility == "excluded":
                        return False
            elif not location_matches(job["location"], location):
                return False

        if job_type and job["job_type"] != job_type:
            return False

        if work_mode and job["work_mode"] != work_mode:
            return False

        if experience and job["experience"] not in (
            experience,
            None,
        ):
            return False

        if skill and skill.lower() not in [
            item.lower() for item in job["skills"]
        ]:
            return False

        if cutoff is not None:
            posted = parse_date(job["posted_at"])

            if posted is None or posted < cutoff:
                return False

        return True

    return [job for job in jobs if keep(job)]
