"""Live Gemini provider for AODCL (PROJECT.md §4.1). OFF unless the user enables it.

Status: run against the real API a few times by hand; every recorded response is in
artifacts/ai_runs/ and the demo replays those recordings. A live call is made only when
AI_REQUESTS_ENABLED=true AND GEMINI_API_KEY and GEMINI_MODEL are set AND the daily cap is above
zero. Uses the standard library (no new dependency). The key travels in a header, never in the
URL, and is never logged or stored. One attempt, no retries, 30 s timeout. Only public/synthetic
text is sent (PROJECT.md §4.4).
"""

import json
import re
import urllib.error
import urllib.request

from labeltwin.ai.provider import ProviderResult

ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
PLACEHOLDER_MODELS = {"", "SELECT_A_MODEL_VERIFIED_AS_FREE_ON_THE_CURRENT_PRICING_PAGE"}


class GeminiUnavailable(RuntimeError):
    pass


def _reason(exc: urllib.error.HTTPError, key: str) -> str:
    """Google's own short explanation, without the key, links or long (project) numbers."""
    try:
        text = str(json.loads(exc.read())["error"]["message"])
    except (OSError, ValueError, KeyError, TypeError):
        return ""
    text = re.sub(r"https?://\S+", "[link]", text.replace(key, "[key]"))
    text = " ".join(re.sub(r"\d{6,}", "[number]", text).split())
    return f" ({text[:240]})" if text else ""


class GeminiProvider:
    def __init__(self, api_key: str, model: str, timeout_s: float = 30.0) -> None:
        if not api_key or model in PLACEHOLDER_MODELS:
            raise GeminiUnavailable("Gemini is not configured (key and a confirmed free model)")
        self._key, self.model, self.timeout_s = api_key, model, timeout_s

    def propose(self, task_id: str, prompt: str) -> ProviderResult:
        body = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0, "responseMimeType": "application/json"},
        }
        req = urllib.request.Request(  # noqa: S310  (fixed https endpoint)
            ENDPOINT.format(model=self.model),
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json", "x-goog-api-key": self._key},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:  # noqa: S310
                payload = json.loads(resp.read())
        except urllib.error.HTTPError as exc:  # e.g. 400/403 key, 404 model, 429 quota
            why = _reason(exc, self._key)
            raise GeminiUnavailable(f"Gemini request failed: HTTP {exc.code}{why}") from exc
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            # The message never contains the key: it is only in a request header.
            raise GeminiUnavailable(f"Gemini request failed: {type(exc).__name__}") from exc
        try:
            text = payload["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError):
            text = json.dumps(payload)  # the schema gate will reject it
        return ProviderResult(str(text), "LIVE", "gemini", self.model)
