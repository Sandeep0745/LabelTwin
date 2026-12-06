"""Live Gemini provider for AODCL (PROJECT.md §4.1). OFF unless the user enables it.

Status: BUILT but NEVER RUN against the real API (user decision, 22 Nov: offline now, Gemini
later). It is used only when AI_REQUESTS_ENABLED=true AND GEMINI_API_KEY and GEMINI_MODEL are set
AND the daily cap is above zero. Uses the standard library (no new dependency). The key travels
in a header, never in the URL, and is never logged or stored. One attempt, no retries, 30 s
timeout. Only public/synthetic text is sent (PROJECT.md §4.4).
"""

import json
import urllib.error
import urllib.request

from labeltwin.ai.provider import ProviderResult

ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
PLACEHOLDER_MODELS = {"", "SELECT_A_MODEL_VERIFIED_AS_FREE_ON_THE_CURRENT_PRICING_PAGE"}


class GeminiUnavailable(RuntimeError):
    pass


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
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            # The message never contains the key: it is only in a request header.
            raise GeminiUnavailable(f"Gemini request failed: {type(exc).__name__}") from exc
        try:
            text = payload["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError):
            text = json.dumps(payload)  # the schema gate will reject it
        return ProviderResult(str(text), "LIVE", "gemini", self.model)
