"""Provider-neutral AI layer. Routers call this module only; to add another provider (e.g. OpenAI, Claude),
write a class with the same `generate` signature and register it in `_load`. Set AI_PROVIDER in .env."""
import json
import re


class AIUnavailable(Exception):
    """Raised with a user-safe message when the AI cannot answer."""


def parse_json(text: str):
    """Parse model output as JSON, tolerating ```json fences. Raises AIUnavailable if unusable."""
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.IGNORECASE)
    try:
        return json.loads(cleaned)
    except ValueError:
        m = re.search(r"(\{.*\}|\[.*\])", cleaned, re.DOTALL)
        if m:
            try:
                return json.loads(m.group(1))
            except ValueError:
                pass
    raise AIUnavailable("The AI returned a response we could not read. Please try again.")


def _load(name: str):
    if name == "gemini":
        from app.services.gemini import GeminiProvider

        return GeminiProvider()
    raise AIUnavailable(f"AI provider '{name}' is not supported. Check AI_PROVIDER in the backend .env file.")


async def generate(prompt: str, *, system: str | None = None, json_mode: bool = False,
                   temperature: float = 0.3, cache: bool = True, timeout: float = 40.0) -> str:
    from app.core.config import get_settings

    provider = _load(get_settings().ai_provider)
    return await provider.generate(prompt, system=system, json_mode=json_mode, temperature=temperature,
                                   cache=cache, timeout=timeout)
