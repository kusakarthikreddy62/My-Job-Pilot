"""Gemini client (REST). The API key lives only in backend config. Handles timeouts, rate limits,
malformed output, and caches identical requests. Gemini is NOT a live web-search tool."""
import hashlib
import json
import logging
import re
import time

import httpx

from app.core.config import get_settings
from app.services.ai_service import AIUnavailable, parse_json  # noqa: F401  (re-exported)

log = logging.getLogger(__name__)

API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
_CACHE: dict[str, tuple[float, str]] = {}
CACHE_TTL = 6 * 3600
CACHE_MAX = 300


def _provider_error_fields(response: httpx.Response) -> tuple[str, str]:
    try:
        payload = response.json()
    except (TypeError, ValueError):
        return "unknown", "unknown"

    error = payload.get("error") if isinstance(payload, dict) else None
    if not isinstance(error, dict):
        return "unknown", "unknown"

    code = error.get("code")
    safe_code = str(code) if isinstance(code, int) and not isinstance(code, bool) and 100 <= code <= 599 else "unknown"
    status = error.get("status")
    safe_status = status if isinstance(status, str) and re.fullmatch(r"[A-Z][A-Z0-9_]{0,63}", status) else "unknown"
    return safe_code, safe_status


def _cache_get(key: str) -> str | None:
    hit = _CACHE.get(key)
    if hit and time.time() - hit[0] < CACHE_TTL:
        return hit[1]
    _CACHE.pop(key, None)
    return None


def _cache_put(key: str, value: str) -> None:
    if len(_CACHE) >= CACHE_MAX:
        _CACHE.pop(min(_CACHE, key=lambda k: _CACHE[k][0]))
    _CACHE[key] = (time.time(), value)


async def generate(prompt: str, *, system: str | None = None, json_mode: bool = False,
                   temperature: float = 0.3, cache: bool = True, timeout: float = 40.0) -> str:
    s = get_settings()
    if not s.gemini_api_key:
        raise AIUnavailable("AI features are not configured. Add GEMINI_API_KEY to the backend .env file.")
    # Keep temperature in the call interface for compatibility, but do not send deprecated sampling controls.
    key = hashlib.sha256(json.dumps([s.gemini_model, system, prompt, json_mode]).encode()).hexdigest()
    if cache and (hit := _cache_get(key)):
        return hit

    body: dict = {"contents": [{"role": "user", "parts": [{"text": prompt}]}]}
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    if json_mode:
        body["generationConfig"] = {"responseMimeType": "application/json"}

    last_err = "AI request failed."
    for attempt in range(2):
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                r = await client.post(API.format(model=s.gemini_model), json=body,
                                      headers={"x-goog-api-key": s.gemini_api_key})
        except httpx.TimeoutException:
            last_err = "The AI service took too long to respond. Please try again."
            continue
        except httpx.HTTPError:
            last_err = "Could not reach the AI service. Check your internet connection."
            continue
        if not r.is_success:
            provider_code, provider_status = _provider_error_fields(r)
            log.warning(
                "Gemini API request failed (http_status=%d provider_error_code=%s provider_error_status=%s)",
                r.status_code,
                provider_code,
                provider_status,
            )
        if r.status_code == 429:
            raise AIUnavailable("The free AI quota is used up for now. Please try again later.")
        if r.status_code in (400, 401, 403):
            raise AIUnavailable("The AI service rejected the request. Check GEMINI_API_KEY and GEMINI_MODEL.")
        if r.status_code >= 500:
            last_err = "The AI service is temporarily unavailable."
            continue
        try:
            text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, ValueError, TypeError):
            raise AIUnavailable("The AI returned an empty or blocked response. Try rephrasing.") from None
        if cache:
            _cache_put(key, text)
        return text
    raise AIUnavailable(last_err)


class GeminiProvider:
    name = "gemini"

    async def generate(self, prompt: str, *, system: str | None = None, json_mode: bool = False,
                       temperature: float = 0.3, cache: bool = True, timeout: float = 40.0) -> str:
        return await generate(prompt, system=system, json_mode=json_mode, temperature=temperature,
                              cache=cache, timeout=timeout)
