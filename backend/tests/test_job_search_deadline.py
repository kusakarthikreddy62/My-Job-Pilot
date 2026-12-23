import asyncio
import logging
import time
from collections.abc import Awaitable, Callable

import pytest

from app.services import job_sources
from app.services.normalize import build_job

Provider = Callable[..., Awaitable[list[dict]]]


@pytest.fixture(autouse=True)
def clear_provider_cache():
    job_sources._cache.clear()
    yield
    job_sources._cache.clear()


def _job(source: str, suffix: str = "one") -> dict:
    job = build_job(
        source=source,
        external_id=suffix,
        title="Backend Engineer",
        company=f"Example {source} {suffix}",
        location="Remote",
        url=f"https://example.com/{source}/{suffix}",
        description="Build backend services",
        posted=None,
        remote_flag=True,
    )
    assert job is not None
    return job


def _set_sources(monkeypatch, providers: dict[str, Provider]) -> None:
    monkeypatch.setattr(job_sources, "SOURCES", providers)
    for name in providers:
        monkeypatch.setitem(job_sources.ATTRIBUTION, name, f"Jobs via {name}")


def test_all_providers_complete_and_log_duration_without_search_terms(monkeypatch, caplog):
    def provider(source: str) -> Provider:
        async def fetch(_q, **_):
            return [_job(source)]
        return fetch

    providers = {name: provider(name) for name in ("provider-a", "provider-b", "provider-c")}
    _set_sources(monkeypatch, providers)

    with caplog.at_level(logging.INFO, logger="app.services.job_sources"):
        result = asyncio.run(job_sources.search_jobs(q="backend"))

    assert result["total"] == 3
    assert [source["ok"] for source in result["sources"]] == [True, True, True]
    assert all("completed in" in record.message for record in caplog.records)
    assert "backend" not in caplog.text


def test_single_slow_provider_times_out(monkeypatch):
    monkeypatch.setattr(job_sources, "SEARCH_DEADLINE", 0.03)

    async def slow(_q, **_):
        await asyncio.sleep(1)
        return [_job("slow")]

    _set_sources(monkeypatch, {"slow": slow})
    started = time.monotonic()
    result = asyncio.run(job_sources.search_jobs(q="backend"))
    elapsed = time.monotonic() - started

    assert elapsed < 0.3
    assert result["jobs"] == []
    assert result["sources"][0]["ok"] is False
    assert "timed out" in result["sources"][0]["error"].lower()


def test_multiple_slow_providers_share_one_overall_deadline(monkeypatch):
    monkeypatch.setattr(job_sources, "SEARCH_DEADLINE", 0.06)
    calls: list[str] = []

    async def first(_q, **_):
        calls.append("first")
        await asyncio.sleep(0.02)
        return [_job("first")]

    async def second(_q, **_):
        calls.append("second")
        await asyncio.sleep(1)
        return [_job("second")]

    async def third(_q, **_):
        calls.append("third")
        return [_job("third")]

    _set_sources(monkeypatch, {"first": first, "second": second, "third": third})
    started = time.monotonic()
    result = asyncio.run(job_sources.search_jobs(q="backend"))
    elapsed = time.monotonic() - started

    assert elapsed < 0.3
    assert calls == ["first", "second"]
    assert [job["source"] for job in result["jobs"]] == ["first"]
    assert [source["ok"] for source in result["sources"]] == [True, False, False]
    assert result["sources"][2]["error"] == "Search deadline exceeded"


def test_partial_provider_results_are_kept_with_successful_provider_results(monkeypatch):
    partial_job = _job("partial")

    async def partial(_q, **_):
        raise job_sources.PartialProviderResult([partial_job], "Later page unavailable")

    async def successful(_q, **_):
        return [_job("successful")]

    _set_sources(monkeypatch, {"partial": partial, "successful": successful})
    result = asyncio.run(job_sources.search_jobs(q="backend"))

    assert {job["source"] for job in result["jobs"]} == {"partial", "successful"}
    assert result["sources"][0]["ok"] is False
    assert result["sources"][0]["count"] == 1
    assert result["sources"][1]["ok"] is True


def test_no_provider_results_returns_compatible_empty_response(monkeypatch):
    async def unavailable(_q, **_):
        raise LookupError("not configured")

    _set_sources(monkeypatch, {"unavailable-a": unavailable, "unavailable-b": unavailable})
    result = asyncio.run(job_sources.search_jobs(q="backend"))

    assert result["jobs"] == []
    assert result["total"] == 0
    assert len(result["sources"]) == 2
    assert all(source["ok"] is False and source["count"] == 0 for source in result["sources"])
