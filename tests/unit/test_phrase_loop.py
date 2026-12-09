"""ADR-047: the writer gets the reasons and tries again; a translation is read back first."""

import json
from typing import Any

import pytest

from labeltwin.ai.phrase_draft import DraftRequest, build_prompt
from labeltwin.ai.phrase_loop import MAX_ROUNDS, best, run_loop
from labeltwin.ai.provider import NullProvider, ProviderResult
from labeltwin.verification.translation import load_glossary

GOOD = "Nur zum Einmalgebrauch. Nicht wiederverwenden."
WRONG = "Nur zum Einmalgebrauch. Wiederverwenden."
ENGLISH = "Single use only. Do not reuse."


def req(language: str = "de", **kw: Any) -> DraftRequest:
    values: dict[str, Any] = {
        "phrase_key": "SINGLE_USE",
        "purpose": "Single use",
        "language": language,
        "english_text": ENGLISH,
        "current_text": None,
        "current_status": None,
        "excerpts": (),
        "glossary": (),
    }
    return DraftRequest(**(values | kw))


class Model:
    """Answers in order; "" means no model answered. Keeps every (task, prompt)."""

    def __init__(self, drafts: list[str], backs: list[str] | None = None) -> None:
        self.drafts, self.backs = list(drafts), list(backs or [])
        self.seen: list[tuple[str, str]] = []

    def __call__(self, task: str, prompt: str) -> ProviderResult:
        self.seen.append((task, prompt))
        back = "-back" in task
        text = (self.backs if back else self.drafts).pop(0)
        if not text:
            return NullProvider().propose(task, prompt)
        answer: dict[str, Any] = (
            {"back_translation": text, "notes": "", "abstain": False}
            if back
            else {"text": text, "rationale": "", "source_quote": "", "abstain": False}
        )
        return ProviderResult(json.dumps(answer), "FIXTURE", "test", None)


def test_a_rejected_wording_is_sent_back_with_its_reason() -> None:
    model = Model(["Approved for single use. Do not reuse.", "For single use. Do not reuse."])
    tries = run_loop(req("en", current_text=ENGLISH), load_glossary(), model)
    assert [t.check.decision for t in tries] == ["REJECTED", "NEEDS_REVIEW"]
    assert best(tries).no == 2
    (_, first), (task, second) = model.seen
    assert first == build_prompt(req("en", current_text=ENGLISH))  # recorded answers still fit it
    assert task.endswith("-try2") and "FORBIDDEN_CLAIM" in second and "approved" in second


def test_a_translation_that_lost_its_negation_is_corrected() -> None:
    model = Model([WRONG, GOOD], ["Single use only. Reuse.", ENGLISH])
    tries = run_loop(req(), load_glossary(), model)
    assert [code for code, _ in tries[0].problems][:1] == ["NEGATION_LOST"]
    assert tries[0].check.decision == "NEEDS_REVIEW"  # the wording checks alone did not see it
    assert best(tries).check.text == GOOD and tries[1].problems == ()
    for task, prompt in model.seen:
        if "-back" in task:
            assert ENGLISH not in prompt  # the reader never sees the answer
    assert "Single use only. Reuse." in model.seen[2][1]


def test_it_stops_after_three_tries_and_keeps_the_usable_text() -> None:
    texts = [WRONG, "Einmalgebrauch. Wiederverwenden.", "Garantiert nur zum Einmalgebrauch."]
    model = Model(texts, ["Single use only. Reuse.", "Single use. Reuse."])
    tries = run_loop(req(), load_glossary(), model)
    assert len(tries) == MAX_ROUNDS and tries[2].check.decision == "REJECTED"
    assert best(tries).no == 2 and best(tries).problems  # shown with its difference, not hidden


@pytest.mark.parametrize(
    ("drafts", "backs", "count", "shown"),
    [
        ([WRONG, WRONG], ["Reuse.", "Reuse."], 2, 2),  # the same text again: no third call
        ([GOOD], [""], 1, 1),  # nobody could read it back: advice missing, not a failure
        (["Garantiert einmal", ""], [], 2, 1),  # model gone: the answered try is shown
        ([""], [], 1, 1),
    ],
)
def test_when_the_loop_ends(drafts: list[str], backs: list[str], count: int, shown: int) -> None:
    tries = run_loop(req(), load_glossary(), Model(drafts, backs))
    assert len(tries) == count and best(tries).no == shown
