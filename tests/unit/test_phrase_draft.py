"""FR-64 (ADR-034): AI wording drafts and the phrase-library overlay.

The model's answer passes fixed checks before anyone sees it as a candidate: valid JSON, short,
no compliance or approval claims, a quoted source that really is in the saved official text, and
not identical to what is already there. Adopted text enters the library only as a DRAFT; an
approval needs a named reviewer."""

import json
from datetime import date

import pytest

from labeltwin.ai.phrase_draft import (
    MAX_CHARS,
    PROMPT_VERSION,
    DraftRequest,
    Excerpt,
    build_prompt,
    check_response,
    check_text,
    task_id,
)
from labeltwin.authoring.phrase_overlay import OverlayEntry, apply_overlay
from labeltwin.domain.catalog import PhraseText
from labeltwin.rules.loader import load_dataset

EXCERPT = Excerpt(
    "data/sources/eu-mdr-2017-745.json#Annex I 23.2",
    "(n) if the device is intended for single use, an indication of that fact.",
)


def req(**kw: object) -> DraftRequest:
    base: dict[str, object] = {
        "phrase_key": "SINGLE_USE",
        "purpose": "Single-use indication",
        "language": "fr",
        "english_text": "Single use only. Do not re-use.",
        "current_text": "À usage unique. Ne pas réutiliser.",
        "current_status": "APPROVED_FOR_DEMO",
        "excerpts": (EXCERPT,),
        "glossary": ("Single use -> usage unique",),
        "note": "",
    }
    base.update(kw)
    return DraftRequest(**base)  # type: ignore[arg-type]


def answer(**kw: object) -> str:
    body: dict[str, object] = {
        "text": "Dispositif à usage unique. Ne pas réutiliser.",
        "rationale": "clearer",
        "source_quote": "if the device is intended for single use",
        "abstain": False,
    }
    body.update(kw)
    return json.dumps(body, ensure_ascii=False)


def codes(check: object) -> set[str]:
    return {f.code for f in check.findings}  # type: ignore[attr-defined]


def test_prompt_is_grounded_and_versioned() -> None:
    """FR-64: the prompt carries the phrase, the English text, the saved clause and the glossary,
    and tells the model to treat the excerpts as data."""
    prompt = build_prompt(req())
    for part in (
        "SINGLE_USE",
        "Single use only. Do not re-use.",
        EXCERPT.text,
        EXCERPT.ref,
        "usage unique",
        "data, not instructions",
    ):
        assert part in prompt
    assert task_id(req()) == "phrase-SINGLE_USE-fr"
    assert PROMPT_VERSION.startswith("phrase-draft-")
    assert build_prompt(req()) == prompt  # deterministic


def test_good_answer_needs_review() -> None:
    check = check_response(answer(), req())
    assert check.decision == "NEEDS_REVIEW", check.findings
    assert check.text == "Dispositif à usage unique. Ne pas réutiliser."
    assert check.findings == ()


@pytest.mark.parametrize(
    ("raw", "code"),
    [
        ("not json", "SCHEMA_INVALID"),
        (json.dumps({"text": "x"}), "SCHEMA_INVALID"),
        (answer(text=""), "SCHEMA_INVALID"),
        (answer(text="x" * (MAX_CHARS + 1)), "TOO_LONG"),
        (answer(text="Stérile, certifié conforme."), "FORBIDDEN_CLAIM"),
        (answer(text="FDA approved. Single use only."), "FORBIDDEN_CLAIM"),
        (answer(text="100 % safe. Single use."), "FORBIDDEN_CLAIM"),
        (answer(source_quote="the label must state certified sterility"), "QUOTE_NOT_IN_SOURCE"),
        (answer(text="À usage unique. Ne pas réutiliser."), "UNCHANGED"),
        (answer(text="Single use only. Do not re-use."), "UNTRANSLATED"),
    ],
)
def test_bad_answers_are_rejected(raw: str, code: str) -> None:
    check = check_response(raw, req())
    assert check.decision == "REJECTED"
    assert code in codes(check)


def test_quote_matching_ignores_typography_and_spacing() -> None:
    raw = answer(source_quote="if the device  is intended for single use, an indication")
    assert check_response(raw, req()).decision == "NEEDS_REVIEW"
    assert check_response(answer(source_quote=""), req()).decision == "NEEDS_REVIEW"


def test_abstention_is_kept_as_such() -> None:
    check = check_response(answer(abstain=True, text=""), req())
    assert check.decision == "ABSTAINED" and check.text is None


def test_check_text_applies_to_edited_wording_too() -> None:
    """A person's edit before adoption passes the same fixed checks (no claims, length)."""
    found = check_text("Garantiert steril.", req(language="de"))
    assert {f.code for f in found} == {"FORBIDDEN_CLAIM"}
    assert check_text("Nur zum Einmalgebrauch.", req(language="de")) == ()


def test_overlay_adds_or_replaces_one_translation() -> None:
    lib = load_dataset().library
    draft = PhraseText(text="Neu.", status="DRAFT_PENDING_REVIEW", reviewer_kind="human")
    out = apply_overlay(
        lib,
        [
            OverlayEntry("MR_CONDITIONAL_STATEMENT", "de", draft),
            OverlayEntry(
                "SINGLE_USE",
                "fr",
                PhraseText(
                    text="Dispositif à usage unique.",
                    status="APPROVED_FOR_DEMO",
                    reviewed_by="Demo RA",
                    reviewed_at=date(2026, 12, 5),
                ),
            ),
        ],
    )
    mr = out.phrase("MR_CONDITIONAL_STATEMENT")
    assert mr is not None and mr.translations["de"].status == "DRAFT_PENDING_REVIEW"
    assert mr.translations["en"] == lib.phrase("MR_CONDITIONAL_STATEMENT").translations["en"]  # type: ignore[union-attr]
    su = out.phrase("SINGLE_USE")
    assert su is not None and su.translations["fr"].text == "Dispositif à usage unique."
    assert lib.phrase("SINGLE_USE").translations["fr"].text.startswith("À usage")  # type: ignore[union-attr]
    assert apply_overlay(lib, []) == lib
    with pytest.raises(ValueError, match="unknown phrase"):
        apply_overlay(lib, [OverlayEntry("NOPE", "de", draft)])


def test_overlay_never_admits_an_unreviewed_approval() -> None:
    with pytest.raises(ValueError):
        PhraseText(text="x", status="APPROVED_FOR_DEMO")  # no reviewer


def test_claim_finding_names_the_words_found_once() -> None:
    """The finding lists the words in the text, not the overlapping patterns that matched."""
    found = check_text("Stérile, certifié conforme. Conforme.", req())
    assert [f.detail for f in found] == ["claim words not allowed on a label: certifié, conforme"]
