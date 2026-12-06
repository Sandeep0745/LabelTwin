"""AIProvider interface (FR-61) and the two offline providers.

* NullProvider: deterministic, always abstains. The default when AI requests are off.
* FixtureProvider: replays a HAND-WRITTEN response file and labels it FIXTURE. A fixture is a test
  input written by a person (here: Claude), never a recorded model output, and must never be
  presented as one.
* A live provider (Gemini) lives in the API layer, because core code makes no network calls.
"""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

from labeltwin.ai.corpus import CORPUS_DIR

ProviderKind = Literal["NULL", "FIXTURE", "LIVE", "RECORDED"]  # RECORDED: ADR-023 replay


@dataclass(frozen=True)
class ProviderResult:
    raw_text: str
    kind: ProviderKind
    provider: str
    model: str | None


class AIProvider(Protocol):
    def propose(self, task_id: str, prompt: str) -> ProviderResult: ...


class NullProvider:
    def propose(self, task_id: str, prompt: str) -> ProviderResult:
        body = {
            "schema_version": "aodcl-candidate-1",
            "candidate_id": "cand-null",
            "source_snapshot_sha256": "sha256:" + "0" * 64,
            "retrieved_spans": [],
            "action": "UNKNOWN",
            "rationale": "AI requests are disabled; no proposal was made.",
            "abstain": True,
            "abstain_reason": "AI_DISABLED",
            "confidence_is_not_calibrated": True,
            "approval_state": "UNAPPROVED",
        }
        return ProviderResult(json.dumps(body), "NULL", "null", None)


class FixtureProvider:
    """Replays data/ai_corpus/fixtures/<task_id>.json|.txt; falls back to NullProvider."""

    def __init__(self, root: Path = CORPUS_DIR / "fixtures") -> None:
        self.root = root

    def has(self, task_id: str) -> bool:
        return any((self.root / f"{task_id}{ext}").is_file() for ext in (".json", ".txt"))

    def propose(self, task_id: str, prompt: str) -> ProviderResult:
        for ext in (".json", ".txt"):
            path = self.root / f"{task_id}{ext}"
            if path.is_file():
                return ProviderResult(
                    path.read_text(encoding="utf-8"), "FIXTURE", "hand-written fixture", None
                )
        return NullProvider().propose(task_id, prompt)
