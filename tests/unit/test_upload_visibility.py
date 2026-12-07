"""FR-45 (upload-check 0.3.0): text in a PDF's text layer must also be visibly printed, OCR uses the
variant language's model, and implausible files are refused. Faults are made by editing a clean
render; every one must leave the element MISSING (blocking), never FOUND."""

from pathlib import Path
from typing import Any

import pymupdf
import pytest

from labeltwin.rules.loader import Dataset
from labeltwin.verification.upload_check import (
    MAX_PAGES,
    OCR_LANGUAGES,
    UploadError,
    check_upload,
    ocr_model,
)
from tests.unit.test_upload_check import Label, codes, ds, make, run, status, supplied

__all__ = ["ds"]  # module fixture re-used


def target(lab: Label) -> Any:
    return next(s for s in lab.plan.slots if s.element_key == "MANUFACTURER_NAME")


def edited(lab: Label, fn: Any) -> bytes:
    with pymupdf.open(stream=lab.pdf, filetype="pdf") as doc:
        fn(doc[0], target(lab).text)
        return doc.tobytes()


def first_words(page: pymupdf.Page, text: str) -> pymupdf.Rect:
    return page.search_for(" ".join(text.split()[:2]))[0]


def cover(page: pymupdf.Page, text: str) -> None:
    r = first_words(page, text)
    box = pymupdf.Rect(r.x0 - 1, r.y0 - 1, r.x1 + 200, r.y1 + 30)
    page.draw_rect(box, color=(1, 1, 1), fill=(1, 1, 1))


def white_on_white(page: pymupdf.Page, text: str) -> None:
    r = first_words(page, text)
    page.add_redact_annot(pymupdf.Rect(r.x0, r.y0, r.x1 + 400, r.y1 + 40))
    page.apply_redactions(images=0, graphics=0)
    page.insert_textbox(
        pymupdf.Rect(r.x0, r.y0 - 2, r.x0 + 400, r.y1 + 60), text, fontsize=7, color=(1, 1, 1)
    )


def invisible_mode(page: pymupdf.Page, text: str) -> None:
    r = first_words(page, text)
    page.add_redact_annot(pymupdf.Rect(r.x0, r.y0, r.x1 + 400, r.y1 + 40))
    page.apply_redactions(images=0, graphics=0)
    page.insert_textbox(
        pymupdf.Rect(r.x0, r.y0 - 2, r.x0 + 400, r.y1 + 60), text, fontsize=7, render_mode=3
    )


def crop_away(page: pymupdf.Page, text: str) -> None:
    page.set_cropbox(pymupdf.Rect(0, 0, page.rect.width, first_words(page, text).y0 - 2))


@pytest.mark.parametrize(
    ("market", "lang", "pack"),
    [("US", "en", "unit"), ("EU", "de", "unit"), ("EU", "fr", "shelf")],
)
def test_clean_labels_have_no_visibility_findings(
    ds: Dataset, market: str, lang: str, pack: str
) -> None:
    lab = make(ds, market, lang, pack)
    report = run(ds, lab, lab.pdf, **supplied(lab))
    assert not {"TEXT_NOT_VISIBLE", "TEXT_OUTSIDE_PRINT_AREA"} & codes(report)
    assert report.verdict == "SELECTED_CHECKS_PASSED"


@pytest.mark.parametrize("fault", [cover, white_on_white, invisible_mode], ids=lambda f: f.__name__)
def test_text_layer_text_that_is_not_printed_is_missing(ds: Dataset, fault: Any) -> None:
    lab = make(ds)
    report = run(ds, lab, edited(lab, fault), **supplied(lab))
    assert "TEXT_NOT_VISIBLE" in codes(report, "MANUFACTURER_NAME")
    assert status(report, "MANUFACTURER_NAME") == "MISSING"
    assert report.verdict == "BLOCKED"


def test_text_cropped_off_the_page_is_not_found(ds: Dataset) -> None:
    lab = make(ds)
    report = run(ds, lab, edited(lab, crop_away), **supplied(lab))
    assert status(report, "MANUFACTURER_NAME") == "MISSING"
    assert report.verdict == "BLOCKED"


def test_visibility_check_can_be_switched_off_only_explicitly(ds: Dataset) -> None:
    lab = make(ds)
    report = run(ds, lab, edited(lab, cover), visibility=False, **supplied(lab))
    assert "TEXT_NOT_VISIBLE" not in codes(report)


def test_ocr_model_follows_the_variant_language() -> None:
    assert OCR_LANGUAGES == {"en": "eng", "de": "deu+eng", "fr": "fra+eng"}
    assert ocr_model("en") == ("eng", True)
    assert ocr_model("de") == ("deu+eng", True)
    assert ocr_model("fr") == ("fra+eng", True)
    assert ocr_model("xx") == ("eng", True)  # no mapping: English, the default model


def test_missing_language_model_falls_back_and_says_so(tmp_path: Path) -> None:
    (tmp_path / "eng.traineddata").write_bytes(b"x")
    assert ocr_model("de", tmp_path) == ("eng", False)


def test_bundled_models_are_pinned() -> None:
    import hashlib

    from labeltwin.verification.upload_check import TESSDATA

    readme = (TESSDATA / "README.txt").read_text(encoding="utf-8")
    for name in ("eng", "deu", "fra"):
        digest = hashlib.sha256((TESSDATA / f"{name}.traineddata").read_bytes()).hexdigest()
        assert digest in readme, name


def test_implausible_files_are_refused(ds: Dataset) -> None:
    lab = make(ds)
    big = pymupdf.open()
    big.new_page(width=5000, height=5000)
    many = pymupdf.open()
    for _ in range(MAX_PAGES + 1):
        many.new_page()
    for bad in (big.tobytes(), many.tobytes()):
        with pytest.raises(UploadError):
            check_upload(bad, lab.plan, lab.compiled, lab.facts)


def test_ocr_token_matching_ignores_only_punctuation_between_words() -> None:
    from labeltwin.verification.upload_check import _drop_separators, locate

    header = "CentraLine Demo CVC · 7 Fr · 20 cm · 1-lumen · REF CVC7020-20-1L"
    read = "CentraLine Demo CVC : 7 Fr: 20 cm: 1-lumen -: REF CVC7020-20-1L Zenith"
    assert locate(_drop_separators(header), [_drop_separators(read)]).kind == "FOUND"
    for wrong in (
        read.replace("20 cm", "15 cm"),
        read.replace("1-lumen", "3-lumen"),
        read.replace("CVC7020-20-1L", "CVC7020-20-3L"),
        read.replace("REF ", ""),
    ):
        assert locate(_drop_separators(header), [_drop_separators(wrong)]).kind != "FOUND"
