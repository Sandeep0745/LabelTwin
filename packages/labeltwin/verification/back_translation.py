"""Fixed comparison of an AI back-translation with the reviewed English (FR-65, ADR-035).

Advisory only: every finding is `review`. It compares what a model read in the German or French
text with the reviewed English source: numbers with units, codes, glossary terms (H-8) and
negations. A wording difference alone is shown as a word diff, not flagged. It cannot prove the
translation right: a back-translation can hide an error (the model may 'fix' it) or invent one.
"""

import re
from dataclasses import dataclass
from typing import Any, Literal

from labeltwin.rules.source_recheck import Segment, diff_text
from labeltwin.verification.translation import (
    Glossary,
    TranslationFinding,
    _has,
    figures,
)
from labeltwin.verification.upload_check import normalise

CHECKER_VERSION = "back-translation-check-0.1.0"
_NEGATION = re.compile(r"(?<!\w)(?:not|no|never|without|none|nor|cannot)(?!\w)|n't(?!\w)")


def negations(text: str) -> int:
    return len(_NEGATION.findall(normalise(text).casefold()))


@dataclass(frozen=True)
class BackComparison:
    verdict: Literal["NO_DIFFERENCE_FOUND", "REVIEW"]
    findings: tuple[TranslationFinding, ...]
    segments: tuple[Segment, ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "verdict": self.verdict,
            "checker_version": CHECKER_VERSION,
            "findings": [f.as_dict() for f in self.findings],
            "segments": [{"op": s.op, "text": s.text} for s in self.segments],
        }


def compare_back(english: str, back: str, language: str, glossary: Glossary) -> BackComparison:
    """`english`: the reviewed source; `back`: the model's English reading of the `language`
    text."""
    out: list[TranslationFinding] = []

    def flag(code: str, item: str, message: str, expected: Any, actual: Any) -> None:
        out.append(TranslationFinding(code, "review", language, item, message, expected, actual))

    fe, fb = figures(english, "en"), figures(back, "en")
    if fe.numbers != fb.numbers:
        flag(
            "NUMBER_UNIT_MISMATCH",
            "numbers",
            "the back-translation has different numbers or units than the English source",
            fe.numbers_text(),
            fb.numbers_text(),
        )
    if fe.codes != fb.codes:
        flag(
            "CODE_MISMATCH",
            "codes",
            "the back-translation has different codes than the English source",
            sorted(fe.codes.elements()),
            sorted(fb.codes.elements()),
        )
    ne, nb = negations(english), negations(back)
    if ne > nb:
        flag("NEGATION_LOST", "negation", "a negation in the English is missing", ne, nb)
    elif nb > ne:
        flag("NEGATION_ADDED", "negation", "the back-translation has an extra negation", ne, nb)
    for term in glossary.terms:
        if _has(english, term.en) and not _has(back, term.en):
            flag(
                "GLOSSARY_TERM_MISSING",
                term.key,
                f"the English term '{term.en[0]}' does not come back",
                list(term.en),
                None,
            )
    return BackComparison(
        "REVIEW" if out else "NO_DIFFERENCE_FOUND", tuple(out), diff_text(english, back)
    )
