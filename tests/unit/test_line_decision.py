"""ADR-025 (v6 review): the line-check decision table, blocking first.

HOLD on any blocking reason; otherwise REVIEW_REQUIRED when the visible artwork is UNCONFIRMED or
was never compared; ACCEPT only with an artwork MATCH and every identity check passing."""

from labeltwin.manufacturing.linecheck import (
    ArtworkCheck,
    DecodedPack,
    Expected,
    RevisionCode,
    decide,
)

HASH = "sha256:" + "ab" * 32
EXP = Expected("wo-1", "00850000000016", "LOT-1", "rev-2", HASH, "rev-2", {"rev-1": "SUPERSEDED"})
MATCH = ArtworkCheck("MATCH", 0.0)


def pack(revision: str = "rev-2", lot: str = "LOT-1", hash_: str = HASH) -> DecodedPack:
    return DecodedPack(
        product={"01": "00850000000016", "10": lot},
        product_is_gs1=True,
        revision_code=RevisionCode.for_revision(revision, hash_, "wo-1"),
    )


def test_all_checks_and_artwork_match_accept() -> None:
    assert decide(pack(), EXP, MATCH) == ("ACCEPT", [])


def test_6_ambiguous_artwork_difference_requires_review() -> None:
    small = ArtworkCheck("UNCONFIRMED", 0.0015, "small difference: inspect by eye")
    outcome, reasons = decide(pack(), EXP, small)
    assert outcome == "REVIEW_REQUIRED"
    assert [(r.code, r.severity) for r in reasons] == [("ARTWORK_UNCONFIRMED", "review")]
    assert "inspect by eye" in reasons[0].message


def test_7_correct_barcode_and_revision_with_unconfirmed_artwork_is_not_accepted() -> None:
    unconfirmed = ArtworkCheck("UNCONFIRMED", note="capture is not a flat print-job image")
    outcome, reasons = decide(pack(), EXP, unconfirmed)
    assert outcome == "REVIEW_REQUIRED" and [r.code for r in reasons] == ["ARTWORK_UNCONFIRMED"]


def test_8_missing_artwork_comparison_is_not_a_full_accept() -> None:
    outcome, reasons = decide(pack(), EXP, None)
    assert outcome == "REVIEW_REQUIRED"
    assert [(r.code, r.severity) for r in reasons] == [("ARTWORK_NOT_COMPARED", "review")]


def test_9_wrong_revision_with_correct_artwork_is_held() -> None:
    outcome, reasons = decide(pack(revision="rev-1"), EXP, MATCH)
    assert outcome == "HOLD" and [r.code for r in reasons] == ["SUPERSEDED_REVISION"]
    outcome, reasons = decide(pack(revision="rev-9"), EXP, MATCH)
    assert outcome == "HOLD" and [r.code for r in reasons] == ["WRONG_REVISION"]


def test_10_wrong_production_data_with_correct_artwork_is_held() -> None:
    outcome, reasons = decide(pack(lot="LOT-999"), EXP, MATCH)
    assert outcome == "HOLD" and [r.code for r in reasons] == ["LOT_MISMATCH"]


def test_11_blocking_takes_precedence_and_every_finding_is_listed() -> None:
    unconfirmed = ArtworkCheck("UNCONFIRMED", note="capture is not a flat print-job image")
    outcome, reasons = decide(pack(revision="rev-1", lot="LOT-999"), EXP, unconfirmed)
    assert outcome == "HOLD"
    by_code = {r.code: r.severity for r in reasons}
    assert by_code == {
        "ARTWORK_UNCONFIRMED": "review",
        "LOT_MISMATCH": "blocking",
        "SUPERSEDED_REVISION": "blocking",
    }
    outcome, reasons = decide(pack(lot="LOT-999"), EXP, None)
    assert outcome == "HOLD" and {r.code for r in reasons} == {
        "ARTWORK_NOT_COMPARED",
        "LOT_MISMATCH",
    }


def test_mismatch_alone_is_blocking() -> None:
    outcome, reasons = decide(pack(), EXP, ArtworkCheck("MISMATCH", 0.05, "label artwork differs"))
    assert outcome == "HOLD" and [(r.code, r.severity) for r in reasons] == [
        ("ARTWORK_MISMATCH", "blocking")
    ]
