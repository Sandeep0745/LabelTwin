"""The AI design loop (FR-67, ADR-044): propose a layout, hear why it was refused, try again.

Try 1 is the ordinary layout prompt. If the fixed checks refuse every option, the next prompt adds
each refused layout with the reasons, the measured positions and which other widths and barcode
places would fit with the same columns; the model still has to choose. The loop ends at the first
try with an accepted option, when the model makes no suggestion or cannot be reached, and after
MAX_ROUNDS.
The checks never change between tries and the model never sees or edits them.

Every prompt is built only from the wish, the label plan and the earlier answers, so a recorded
answer to each try can be replayed (ADR-040). No network calls here: the caller passes `propose`.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass

from labeltwin.ai.label_layout import (
    LayoutAnswer,
    SuggestedOption,
    build_prompt,
    check_answer,
    task_id,
)
from labeltwin.ai.provider import ProviderResult
from labeltwin.verification.layout_check import (
    Checked,
    LayoutChecker,
    Problem,
    movable_keys,
    positions,
    spec_problems,
)

MAX_ROUNDS = 3
NO_ANSWER = (
    "AI requests are off or the model was unavailable, and there is no recorded answer or "
    "hand-written fixture for this wish on this label"
)


@dataclass(frozen=True)
class Try:
    no: int  # from 1
    prompt: str
    result: ProviderResult
    answer: LayoutAnswer
    options: tuple[tuple[SuggestedOption, Checked], ...] = ()

    @property
    def accepted(self) -> tuple[tuple[SuggestedOption, Checked], ...]:
        return tuple(o for o in self.options if o[1].accepted)


def follow_up(
    first_prompt: str, tries: list[Try], checker: LayoutChecker, standard: Checked
) -> str:
    """The first prompt, every refused answer with its reasons, and how to repair it."""
    parts = []
    for t in tries:
        if t.answer.decision == "REJECTED":
            parts.append(f"Try {t.no}: the answer could not be read ({t.answer.detail}).")
        for option, checked in t.options:
            lines = [f"Try {t.no}, option {json.dumps(option.name, ensure_ascii=False)}: REFUSED"]
            if option.spec is not None:
                lines.append(f"  layout: {json.dumps(option.spec.model_dump(mode='json'))}")
            lines += [f"  reason: {p.code}: {p.detail}" for p in checked.problems]
            if option.spec is not None and checked.rendered is not None:
                where = positions(option.spec, checked.rendered.layout, checker.template)
                lines.append(f"  measured: {where}")
            if option.spec is not None and not spec_problems(option.spec, checker.plan):
                fits = [
                    f"{f'first_column_percent {s.first_column_percent} with ' if two else ''}"
                    f"{s.barcode} ({size:g} pt)"
                    for s, size in checker.fitting(option.spec, standard)
                    for two in (s.first_column_percent is not None,)
                ]
                lines.append(
                    f"  the same columns would fit with: {', '.join(fits)}"
                    if fits
                    else "  these columns fit with no width and no barcode place: move elements"
                )
            parts.append("\n".join(lines))
    return f"""{first_prompt}
This is try {len(tries) + 1} of {MAX_ROUNDS}. Fixed checks refused every layout you gave so far:

{"\n\n".join(parts)}

Repair the reasons above with the smallest change and keep following the wish, first of all. Do not
give a refused layout again, and do not give up a part of the wish only because one layout failed.
DOES_NOT_FIT and SMALLER_TEXT mean that the content is too high for the label. If another width or
barcode place is listed as fitting and it follows the wish, use it. Otherwise move elements the wish
does not name: fewer elements in the column that ends lowest, long texts in the wider column, and
symbols directly after each other, because they share a line and a text between them starts a new
one. Change between one and two columns only if the wish leaves that open. Only if a part of the
wish cannot pass the checks at all, follow the rest and list that part in "ignored".
Answer with JSON only, exactly the same keys as above.
"""


def run_loop(
    wish: str,
    checker: LayoutChecker,
    standard: Checked,
    propose: Callable[[str, str], ProviderResult],
) -> tuple[Try, ...]:
    """At least one try. `propose(task, prompt)` returns kind NULL when no model answered."""
    first = build_prompt(wish, checker.plan, checker.template)
    task = task_id(wish, checker.template.pack_level.value, movable_keys(checker.plan))
    tries: list[Try] = []
    for no in range(1, MAX_ROUNDS + 1):
        prompt = first if no == 1 else follow_up(first, tries, checker, standard)
        # The task differs per try, so a hand-written fixture only ever answers the first one.
        result = propose(task if no == 1 else f"{task}-try{no}", prompt)
        if result.kind == "NULL":
            tries.append(Try(no, prompt, result, LayoutAnswer("ABSTAINED", detail=NO_ANSWER)))
            break
        answer = check_answer(result.raw_text)
        options = tuple((o, _checked(o, checker, standard)) for o in answer.options)
        tries.append(Try(no, prompt, result, answer, options))
        if answer.decision == "ABSTAINED" or tries[-1].accepted:
            break
    return tuple(tries)


def _checked(option: SuggestedOption, checker: LayoutChecker, standard: Checked) -> Checked:
    if option.spec is None:
        invalid = Problem("INVALID_LAYOUT", option.error or "not a valid layout")
        return Checked(None, (invalid,), None, None)
    return checker.check(option.spec, standard)
