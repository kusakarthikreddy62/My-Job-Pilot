import asyncio
import logging
from types import SimpleNamespace

import pytest

from app.services import gemini


class FakeResponse:
    def __init__(self, status_code: int, payload: dict):
        self.status_code = status_code
        self._payload = payload
        self.is_success = 200 <= status_code < 300

    def json(self) -> dict:
        return self._payload


def install_fake_client(monkeypatch, response: FakeResponse, requests: list[dict]) -> None:
    class FakeAsyncClient:
        def __init__(self, **_kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def post(self, url: str, *, json: dict, headers: dict):
            requests.append({"url": url, "json": json, "headers": headers})
            return response

    monkeypatch.setattr(gemini.httpx, "AsyncClient", FakeAsyncClient)
    monkeypatch.setattr(
        gemini,
        "get_settings",
        lambda: SimpleNamespace(gemini_api_key="test-only-key", gemini_model="gemini-3.5-flash-lite"),
    )


def test_generate_omits_temperature_and_preserves_generate_content_request(monkeypatch):
    requests: list[dict] = []
    install_fake_client(
        monkeypatch,
        FakeResponse(200, {"candidates": [{"content": {"parts": [{"text": '{"ok": true}'}]}}]}),
        requests,
    )

    result = asyncio.run(
        gemini.generate("test prompt", system="test instruction", json_mode=True, temperature=0.2, cache=False)
    )

    assert result == '{"ok": true}'
    assert len(requests) == 1
    request = requests[0]
    assert request["url"] == gemini.API.format(model="gemini-3.5-flash-lite")
    assert request["headers"] == {"x-goog-api-key": "test-only-key"}
    assert request["json"]["systemInstruction"] == {"parts": [{"text": "test instruction"}]}
    assert request["json"]["generationConfig"] == {"responseMimeType": "application/json"}
    assert "temperature" not in request["json"]


@pytest.mark.parametrize(
    ("provider_code", "provider_status", "expected_code", "expected_status"),
    [
        (403, "PERMISSION_DENIED", "403", "PERMISSION_DENIED"),
        ("test-only-key", "PERMISSION_DENIED\nGEMINI_API_KEY=test-only-key", "unknown", "unknown"),
    ],
)
def test_provider_errors_log_only_sanitized_status_and_codes(
    monkeypatch, caplog, provider_code, provider_status, expected_code, expected_status
):
    requests: list[dict] = []
    install_fake_client(
        monkeypatch,
        FakeResponse(
            403,
            {
                "error": {
                    "code": provider_code,
                    "status": provider_status,
                    "message": "provider message containing test-only-key",
                }
            },
        ),
        requests,
    )

    with (
        caplog.at_level(logging.WARNING, logger="app.services.gemini"),
        pytest.raises(gemini.AIUnavailable, match="The AI service rejected the request"),
    ):
        asyncio.run(gemini.generate("test prompt", cache=False))

    assert "http_status=403" in caplog.text
    assert f"provider_error_code={expected_code}" in caplog.text
    assert f"provider_error_status={expected_status}" in caplog.text
    assert "test-only-key" not in caplog.text
    assert "provider message" not in caplog.text
