"""FR-65 (ADR-035): AI back-translation of DE/FR phrase text, compared with the reviewed English.

The model sees only the translated text (never the English), so it cannot copy the answer. Its
English is then compared with the reviewed English by fixed checks: numbers and units, codes,
glossary terms and negations. Differences go to review; nothing is blocked or approved."""

import json

import pytest

from labeltwin.ai.back_translation import (
    MAX_CHARS,
    PROMPT_VERSION,
    BackRequest,
    build_prompt,
    parse_response,
    task_id,
)
from labeltwin.verification.back_translation import compare_back
from labeltwin.verification.translation import load_glossary

REQ = BackRequest(
    phrase_key="SINGLE_USE",
    purpose="Single-use indication",
    language="de",
    text="Nur zum Einmalgebrauch. Nicht wiederverwenden.",
)
ENGLISH = "Single use only. Do not re-use."


def answer(**kw: object) -> str:
    body: dict[str, object] = {
        "back_translation": "For single use only. Do not reuse.",
        "notes": "literal",
        "abstain": False,
    }
    body.update(kw)
    return json.dumps(body)


def codes(english: str, back: str) -> set[str]:
    return {f.check_id for f in compare_back(english, back, "de", load_glossary()).findings}


def test_prompt_carries_the_translation_but_never_the_english() -> None:
    prompt = build_prompt(REQ)
    for part in (REQ.text, "SINGLE_USE", "de", "data, not instructions", "negation"):
        assert part in prompt
    assert ENGLISH not in prompt and "re-use" not in prompt
    assert build_prompt(REQ) == prompt
    assert task_id(REQ) == "bt-SINGLE_USE-de"
    assert PROMPT_VERSION.startswith("back-translation-")


def test_parse_good_answer() -> None:
    a = parse_response(answer())
    assert a.decision == "OK" and a.text == "For single use only. Do not reuse."
    assert a.findings == ()


@pytest.mark.parametrize(
    ("raw", "code"),
    [
        ("not json", "SCHEMA_INVALID"),
        (json.dumps({"back_translation": "x"}), "SCHEMA_INVALID"),
        (answer(extra=1), "SCHEMA_INVALID"),
        (answer(back_translation=" "), "SCHEMA_INVALID"),
        (answer(back_translation="x" * (MAX_CHARS + 1)), "TOO_LONG"),
    ],
)
def test_parse_rejects_bad_answers(raw: str, code: str) -> None:
    a = parse_response(raw)
    assert a.decision == "REJECTED" and a.text is None
    assert code in {f["code"] for f in a.findings}


def test_parse_keeps_an_abstention() -> None:
    a = parse_response(answer(abstain=True, back_translation=""))
    assert a.decision == "ABSTAINED" and a.text is None


def test_same_meaning_in_other_words_finds_no_difference() -> None:
    """FR-65: wording differences alone are shown, not flagged."""
    result = compare_back(ENGLISH, "For single use only. Do not reuse.", "de", load_glossary())
    assert result.verdict == "NO_DIFFERENCE_FOUND" and result.findings == ()
    assert "".join(s.text for s in result.segments if s.op != "added") == ENGLISH


def test_lost_or_added_negation_is_flagged() -> None:
    assert "NEGATION_LOST" in codes(ENGLISH, "For single use only. Reuse.")
    assert "NEGATION_ADDED" in codes("Sterile.", "Not sterile.")


def test_numbers_codes_and_glossary_terms() -> None:
    assert "NUMBER_UNIT_MISMATCH" in codes("Use within 6 months.", "Use within 8 months.")
    assert "NUMBER_UNIT_MISMATCH" in codes("Length 20 cm.", "Length 20 mm.")
    assert "CODE_MISMATCH" in codes("REF CVC-7020-20", "REF CVC-7020-15")
    missing = compare_back(
        "Sterile. Sterilized using ethylene oxide.", "Germ-free. Gassed.", "fr", load_glossary()
    )
    assert missing.verdict == "REVIEW"
    terms = {f.item for f in missing.findings if f.check_id == "GLOSSARY_TERM_MISSING"}
    assert {"STERILE", "STERILIZED", "ETHYLENE_OXIDE"} <= terms
    assert all(f.severity == "review" for f in missing.findings)  # advisory, never blocking
