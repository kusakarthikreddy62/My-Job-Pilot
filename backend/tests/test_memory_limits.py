import asyncio
import io
import threading
import zipfile

import docx
import pymupdf
import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.routers import resume as resume_router
from app.services import job_sources, resume_parser
from app.services.normalize import build_job
from tests.conftest import as_user


@pytest.fixture(autouse=True)
def clear_job_search_state():
    job_sources._cache.clear()
    inflight = getattr(job_sources, "_inflight", None)
    if inflight is not None:
        inflight.clear()
    yield
    job_sources._cache.clear()
    if inflight is not None:
        inflight.clear()


def _cached_job(description: str) -> dict:
    return {"description": description}


def _provider_result() -> list[dict]:
    job = build_job(
        source="test", external_id="1", title="Python Engineer", company="Example",
        location="Remote", url="https://example.com/job", description="Python role", posted=None,
    )
    assert job is not None
    return [job]


def test_cache_skips_oversized_entries_without_truncating(monkeypatch):
    monkeypatch.setattr(job_sources, "CACHE_MAX_JOBS_PER_ENTRY", 2)
    monkeypatch.setattr(job_sources, "CACHE_MAX_DESCRIPTION_CHARS", 4)
    too_many = [_cached_job("ok"), _cached_job("ok"), _cached_job("ok")]
    too_long = [_cached_job("12345")]

    job_sources._cache_put("too-many", 1000.0, too_many)
    job_sources._cache_put("too-long", 1000.0, too_long)

    assert "too-many" not in job_sources._cache
    assert "too-long" not in job_sources._cache
    assert len(too_many) == 3
    assert too_long[0]["description"] == "12345"


def test_search_returns_full_description_when_cache_rejects_it(monkeypatch):
    description = "Python backend experience " * 20
    expected = build_job(
        source="test", external_id="long", title="Python Engineer", company="Example",
        location="Remote", url="https://example.com/long", description=description, posted=None,
    )
    assert expected is not None
    monkeypatch.setattr(job_sources, "CACHE_MAX_DESCRIPTION_CHARS", 10)

    async def provider(_q, **_):
        return [expected]

    monkeypatch.setattr(job_sources, "SOURCES", {"test": provider})
    monkeypatch.setitem(job_sources.ATTRIBUTION, "test", "Jobs via Test")
    result = asyncio.run(job_sources.search_jobs(q="python", sources=["test"]))

    assert result["total"] == 1
    assert result["jobs"][0]["description"] == expected["description"]
    assert job_sources._cache == {}


def test_cache_evicts_lru_to_stay_within_global_job_and_text_budgets(monkeypatch):
    monkeypatch.setattr(job_sources, "CACHE_MAX", 10)
    monkeypatch.setattr(job_sources, "CACHE_MAX_JOBS", 2)
    monkeypatch.setattr(job_sources, "CACHE_MAX_TEXT_CHARS", 8)

    job_sources._cache_put("first", 1000.0, [_cached_job("aaaa")])
    job_sources._cache_put("second", 1001.0, [_cached_job("bbbb")])
    assert job_sources._cache_get("first", now=1002.0) is not None
    job_sources._cache_put("third", 1003.0, [_cached_job("cccc")])

    assert list(job_sources._cache) == ["first", "third"]
    assert sum(len(jobs) for _, jobs in job_sources._cache.values()) == 2
    assert sum(len(job["description"]) for _, jobs in job_sources._cache.values() for job in jobs) == 8


def test_concurrent_identical_searches_share_one_provider_fetch(monkeypatch):
    calls = 0

    async def provider(_q, **_):
        nonlocal calls
        calls += 1
        await asyncio.sleep(0.03)
        return _provider_result()

    monkeypatch.setattr(job_sources, "SOURCES", {"test": provider})
    monkeypatch.setitem(job_sources.ATTRIBUTION, "test", "Jobs via Test")

    async def run_searches():
        return await asyncio.gather(
            job_sources.search_jobs(q="python", sources=["test"]),
            job_sources.search_jobs(q="python", sources=["test"]),
        )

    results = asyncio.run(run_searches())

    assert calls == 1
    assert [result["total"] for result in results] == [1, 1]


def test_cancelled_search_does_not_cancel_another_identical_waiter(monkeypatch):
    calls = 0
    started = asyncio.Event()
    release = asyncio.Event()

    async def provider(_q, **_):
        nonlocal calls
        calls += 1
        started.set()
        await release.wait()
        return _provider_result()

    monkeypatch.setattr(job_sources, "SOURCES", {"test": provider})
    monkeypatch.setitem(job_sources.ATTRIBUTION, "test", "Jobs via Test")

    async def run_searches():
        first = asyncio.create_task(job_sources.search_jobs(q="python", sources=["test"]))
        await started.wait()
        second = asyncio.create_task(job_sources.search_jobs(q="python", sources=["test"]))
        await asyncio.sleep(0)
        first.cancel()
        with pytest.raises(asyncio.CancelledError):
            await first
        release.set()
        return await second

    result = asyncio.run(run_searches())

    assert calls == 1
    assert result["total"] == 1


def test_pdf_page_limit_returns_clear_error(monkeypatch):
    document = pymupdf.open()
    document.new_page()
    document.new_page()
    data = document.tobytes()
    document.close()
    monkeypatch.setattr(resume_parser, "MAX_PDF_PAGES", 1)

    with pytest.raises(resume_parser.ResumeError, match="page limit"):
        resume_parser.extract_text("pdf", data)


def test_pdf_content_stream_limit_returns_clear_error(monkeypatch):
    document = pymupdf.open()
    document.new_page().insert_text((72, 72), "Python SQL Git " * 100)
    data = document.tobytes()
    document.close()
    monkeypatch.setattr(resume_parser, "MAX_PDF_PAGE_CONTENT_BYTES", 1)

    with pytest.raises(resume_parser.ResumeError, match="content-stream size limit"):
        resume_parser.extract_text("pdf", data)


def test_docx_expanded_size_limit_returns_clear_error(monkeypatch):
    document = docx.Document()
    document.add_paragraph("Python SQL Git " * 10)
    output = io.BytesIO()
    document.save(output)
    monkeypatch.setattr(resume_parser, "MAX_DOCX_UNCOMPRESSED_BYTES", 1)

    with pytest.raises(resume_parser.ResumeError, match="expanded size limit"):
        resume_parser.extract_text("docx", output.getvalue())


def test_extracted_text_limit_rejects_instead_of_truncating(monkeypatch):
    text = "Python SQL Git " * 20
    monkeypatch.setattr(resume_parser, "MAX_EXTRACTED_TEXT_CHARS", 100)

    with pytest.raises(resume_parser.ResumeError, match="text limit"):
        resume_parser.extract_text("txt", text.encode())

    assert len(text) > 100


def test_upload_byte_limit_is_enforced():
    with pytest.raises(resume_parser.ResumeError, match="larger than 1 MB"):
        resume_parser.validate_upload("resume.txt", b"x" * (1024 * 1024 + 1), 1)


@pytest.mark.parametrize("max_resume_mb", [0, -1])
def test_max_resume_mb_must_be_positive(max_resume_mb):
    with pytest.raises(ValidationError):
        Settings(app_env="test", max_resume_mb=max_resume_mb)


def test_docx_archive_entry_limit_returns_clear_error(monkeypatch):
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        for index in range(3):
            archive.writestr(f"part-{index}.xml", "content")
    monkeypatch.setattr(resume_parser, "MAX_DOCX_ENTRIES", 2)

    with pytest.raises(resume_parser.ResumeError, match="limit"):
        resume_parser.extract_text("docx", output.getvalue())


def test_resume_parser_runs_off_event_loop(client, monkeypatch):
    ran_outside_event_loop = threading.Event()

    def process_resume(kind, data, job_description):
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            ran_outside_event_loop.set()
        return "resume text", {"score": 85}, {}, []

    monkeypatch.setattr(resume_router, "_process_resume", process_resume)
    response = client.post(
        "/api/resume/analyze",
        headers=as_user("resume-worker"),
        data={"job_description": "Python developer role requiring reliable backend experience.", "use_ai": "false"},
        files={"file": ("resume.txt", io.BytesIO(b"Python SQL Git " * 20), "text/plain")},
    )

    assert response.status_code == 200
    assert ran_outside_event_loop.is_set()


def test_resume_processing_overload_returns_safe_retry_error(client, monkeypatch):
    monkeypatch.setattr(resume_router, "_RESUME_PROCESSING_SLOTS", threading.BoundedSemaphore(0))
    response = client.post(
        "/api/resume/analyze",
        headers=as_user("resume-busy"),
        data={"job_description": "Python developer role requiring reliable backend experience.", "use_ai": "false"},
        files={"file": ("resume.txt", io.BytesIO(b"Python SQL Git " * 20), "text/plain")},
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "Resume analysis is busy. Please try again shortly."
