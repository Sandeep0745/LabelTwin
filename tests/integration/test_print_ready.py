"""Scorecard phase 4 (FR-81, ADR-053): the print-ready PDF of a released label, and the preflight
that runs on the artwork first."""

import io

import pymupdf
from PIL import Image
from sqlalchemy import update

from labeltwin.authoring.print_ready import BLEED_MM, MM, preflight
from labeltwin_api.db import models as m
from tests.integration.conftest import Env
from tests.integration.test_governance_api import release, to_approved


def released(e: Env) -> tuple[str, str]:
    _, rid, art = to_approved(e)
    assert release(e, rid).status_code == 200
    return rid, art


def get(e: Env, rid: str) -> object:
    e.as_user("qa")
    return e.c.get(f"/api/v1/labels/{rid}/print-ready.pdf")


def test_a_released_label_prints_unchanged_with_trim_bleed_and_marks(env: Env) -> None:
    rid, art = released(env)
    r = get(env, rid)
    assert r.status_code == 200 and r.headers["X-Artifact-Hash"] == art  # type: ignore[attr-defined]
    env.as_user("qa")
    label = env.c.get(f"/api/v1/labels/{rid}/artwork?format=pdf").content
    with (
        pymupdf.open(stream=r.content, filetype="pdf") as sheet,  # type: ignore[attr-defined]
        pymupdf.open(stream=label, filetype="pdf") as original,
    ):
        page, src = sheet[0], original[0]
        trim, bleed = page.trimbox, page.bleedbox
        assert abs(trim.width - src.rect.width) < 0.01 and abs(trim.height - src.rect.height) < 0.01
        assert abs((bleed.width - trim.width) / 2 - BLEED_MM * MM) < 0.01
        # The label's words, unchanged, inside the trim box.
        assert page.get_text(clip=trim).split() == src.get_text().split()
        # Eight crop-mark lines, all outside the bleed.
        lines = [
            item
            for d in page.get_drawings()
            for item in d["items"]
            if item[0] == "l" and not bleed.contains(item[1]) and not bleed.contains(item[2])
        ]
        assert len(lines) == 8
        slug = page.get_text(clip=pymupdf.Rect(0, bleed.y1, page.rect.x1, page.rect.y1))
        assert rid in slug and art in slug and slug.count("(VALID)") == 2
        assert preflight(r.content).passed  # type: ignore[attr-defined]


def test_only_a_released_label_prints(env: Env) -> None:
    _, rid, _ = to_approved(env)
    r = get(env, rid)
    assert r.status_code == 409 and r.json()["error"]["code"] == "NOT_RELEASED"  # type: ignore[attr-defined]


def test_a_broken_signature_stops_printing(env: Env) -> None:
    rid, _ = released(env)
    with env.db() as s:
        s.execute(update(m.Approval).where(m.Approval.revision_id == rid).values(reason="edited"))
        s.commit()
    r = get(env, rid)
    assert r.status_code == 409 and r.json()["error"]["code"] == "SIGNATURE_INVALID"  # type: ignore[attr-defined]


def _pdf(draw: object) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page(width=200, height=100)
    draw(page)  # type: ignore[operator]
    data: bytes = doc.tobytes()
    doc.close()
    return data


def _png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def test_preflight_catches_a_font_that_is_not_embedded() -> None:
    pdf = _pdf(lambda p: p.insert_text((10, 50), "LOT 123", fontname="helv"))
    failed = {c.code for c in preflight(pdf).checks if not c.passed}
    assert failed == {"FONTS_EMBEDDED"}


def test_preflight_catches_a_low_resolution_picture() -> None:
    photo = Image.radial_gradient("L").resize((40, 40))  # 40 px over 72 pt: 40 dpi
    pdf = _pdf(
        lambda p: (
            p.insert_image(pymupdf.Rect(0, 0, 72, 72), stream=_png(photo)),
            p.insert_text((100, 50), "x", fontname="vera", fontfile=_vera()),
        )
    )
    failed = {c.code for c in preflight(pdf).checks if not c.passed}
    assert failed == {"IMAGE_RESOLUTION"}


def test_preflight_catches_barcode_modules_that_print_too_small() -> None:
    # 2 px per module, and 1 px per 0.1 mm: modules print 0.2 mm wide, below 0.254 mm.
    bars = Image.new("1", (40, 40), 1)
    for x in range(0, 40, 4):
        for y in range(40):
            bars.putpixel((x, y), 0)
            bars.putpixel((x + 1, y), 0)
    side = 4 * MM  # 40 px over 4 mm
    pdf = _pdf(
        lambda p: (
            p.insert_image(pymupdf.Rect(0, 0, side, side), stream=_png(bars)),
            p.insert_text((100, 50), "x", fontname="vera", fontfile=_vera()),
        )
    )
    failed = {c.code for c in preflight(pdf).checks if not c.passed}
    assert failed == {"BARCODE_MODULES"}


def _vera() -> str:
    from pathlib import Path

    import reportlab

    return str(Path(reportlab.__file__).parent / "fonts" / "Vera.ttf")
