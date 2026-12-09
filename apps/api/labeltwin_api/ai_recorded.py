"""Replay of a committed live model response (ADR-023; review fix 3).

For a repeatable demo, AI Lab can replay a response that a real model gave in a committed run,
instead of calling the model again. It is labelled RECORDED everywhere, never FIXTURE (a
hand-written test input) and never LIVE (a new call). The replay is refused if the committed file
changed or if today's prompt differs from the prompt the model actually received.

The smaller AI features (wording, back-translation, plain request, layout) use `ReplayProvider`
(ADR-040): any committed LIVE run in artifacts/ai_runs/ answers the exact prompt it was made for.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path

from labeltwin.ai.blinded import load_cases
from labeltwin.ai.corpus import Task
from labeltwin.ai.phrase_draft import prompt_hash
from labeltwin.ai.provider import AIProvider, NullProvider, ProviderResult
from labeltwin.domain.hashing import sha256_hex
from labeltwin_api.ai_gemini import GeminiUnavailable
from labeltwin_api.config import REPO_ROOT

RUN_DIR = "artifacts/ai_runs/20261122-190941-2126766+dirty-live-gemini-2.5-flash-blinded_v1-POSTHOC"


@dataclass(frozen=True)
class Recorded:
    raw_file: str
    raw_sha256: str
    prompt_file: str
    model: str
    run: str


RECORDED: dict[str, Recorded] = {
    "BL-01": Recorded(
        f"{RUN_DIR}/raw/BL-01.txt",
        "aafb023e44b4c7c1ec063c2ffd7886bb192779d3aa8830e47c4c63c1a69243d6",
        f"{RUN_DIR}/prompts/BL-01.txt",
        "gemini-2.5-flash",
        RUN_DIR.rsplit("/", 1)[-1],
    ),
}


class RecordingUnavailable(RuntimeError):
    pass


class RecordedProvider:
    def __init__(self, root: Path = REPO_ROOT) -> None:
        self.root = root

    def propose(self, task_id: str, prompt: str) -> ProviderResult:
        rec = RECORDED.get(task_id)
        if rec is None:
            raise RecordingUnavailable(f"no recorded response for {task_id}")
        raw = (self.root / rec.raw_file).read_bytes()
        if sha256_hex(raw) != rec.raw_sha256:
            raise RecordingUnavailable(f"{rec.raw_file} changed since it was recorded")
        sent = (self.root / rec.prompt_file).read_text(encoding="utf-8")
        if sent != prompt:
            raise RecordingUnavailable(
                "today's prompt differs from the one the model received: the recorded response "
                "cannot be replayed against it (run the model again instead)"
            )
        return ProviderResult(raw.decode("utf-8"), "RECORDED", "gemini", rec.model)


AI_RUNS = REPO_ROOT / "artifacts" / "ai_runs"


def find_recording(prompt: str, root: Path = AI_RUNS) -> ProviderResult | None:
    """The newest recorded LIVE answer to exactly this prompt, if its files are intact."""
    wanted = prompt_hash(prompt)
    for folder in sorted((p for p in root.glob("*-live-*") if p.is_dir()), reverse=True):
        # Written by the scripts/run_*_live.py recorders; a failed call leaves no such file.
        record = next(
            (f for n in ("result.json", "check.json") if (f := folder / n).is_file()), None
        )
        if record is None:
            continue
        try:
            meta = json.loads(record.read_text(encoding="utf-8"))
            if meta["kind"] != "LIVE" or meta["prompt_hash"] != wanted:
                continue
            raw = (folder / "raw.txt").read_bytes()
            sent = (folder / "prompt.txt").read_bytes().decode("utf-8")
            if sent != prompt or "sha256:" + sha256_hex(raw) != meta["raw_sha256"]:
                continue  # changed since it was recorded: never replayed
            return ProviderResult(raw.decode("utf-8"), "RECORDED", "gemini", str(meta["model"]))
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return None


@dataclass(frozen=True)
class ReplayProvider:
    """A recorded real answer to exactly this prompt, else the fallback (a labelled hand-written
    fixture, or nothing). Makes no network call."""

    fallback: AIProvider
    root: Path = AI_RUNS

    def propose(self, task_id: str, prompt: str) -> ProviderResult:
        return find_recording(prompt, self.root) or self.fallback.propose(task_id, prompt)


@dataclass(frozen=True)
class LiveProvider:
    """A new call; if it fails, a recorded real answer to the same prompt, else nothing. Never a
    hand-written fixture: with AI on, every answer shown is a model's."""

    live: AIProvider
    backup: AIProvider = field(default_factory=lambda: ReplayProvider(NullProvider()))

    def propose(self, task_id: str, prompt: str) -> ProviderResult:
        try:
            return self.live.propose(task_id, prompt)
        except GeminiUnavailable:
            return self.backup.propose(task_id, prompt)


def recorded_tasks() -> dict[str, Task]:
    """The blinded cases that have a recorded live response, offered in AI Lab."""
    return {
        c.id: Task(
            c.id,
            "recorded_live",
            f"{c.task.title} [recorded {RECORDED[c.id].model} response]",
            c.task.change_summary,
            c.task.corpus,
            dict(c.expected),
        )
        for c in load_cases()
        if c.id in RECORDED
    }
