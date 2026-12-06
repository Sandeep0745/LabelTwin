"""Replay of a committed live model response (ADR-023; review fix 3).

For a repeatable demo, AI Lab can replay a response that a real model gave in a committed run,
instead of calling the model again. It is labelled RECORDED everywhere, never FIXTURE (a
hand-written test input) and never LIVE (a new call). The replay is refused if the committed file
changed or if today's prompt differs from the prompt the model actually received.
"""

from dataclasses import dataclass
from pathlib import Path

from labeltwin.ai.blinded import load_cases
from labeltwin.ai.corpus import Task
from labeltwin.ai.provider import ProviderResult
from labeltwin.domain.hashing import sha256_hex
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
