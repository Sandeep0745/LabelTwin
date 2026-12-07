"""ADR-025 (v6 review): manufacturing acceptance semantics, end to end through the scan API.

ACCEPT needs every identity check AND an artwork MATCH. An UNCONFIRMED artwork comparison is
REVIEW_REQUIRED, never ACCEPT. A blocking reason (wrong data, wrong revision, MISMATCH) is HOLD.
Simulated line-side check: a demonstration, never line clearance."""

import io

from PIL import Image

from labeltwin.authoring.render import pdf_to_png
from tests.integration.conftest import Env
from tests.integration.test_line_check import (
    _blank_label_text,
    codes,
    print_job,
    release_all_of_a,
    scan,
    work_order,
)


def _job(env: Env, **kw: str) -> tuple[str, bytes]:
    release_all_of_a(env)
    wo = work_order(env, "2026-11-21", **kw).json()["work_order_id"]
    return wo, print_job(env, wo)


def _png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def _render(job: bytes) -> Image.Image:
    return Image.open(io.BytesIO(pdf_to_png(job, 200))).convert("RGB")


def _assert_review(result: dict, status: str = "UNCONFIRMED") -> None:  # type: ignore[type-arg]
    assert result["outcome"] == "REVIEW_REQUIRED", result
    assert result["artwork"]["status"] == status
    assert codes(result) == {"ARTWORK_UNCONFIRMED"}, result
    assert all(r["severity"] == "review" for r in result["reasons"])


def test_1_exact_flat_match_is_accepted(env: Env) -> None:
    wo, job = _job(env)
    result = scan(env, wo, job)
    assert result["outcome"] == "ACCEPT" and result["artwork"]["status"] == "MATCH", result
    assert result["reasons"] == []


def test_2_incorrect_artwork_is_held(env: Env) -> None:
    wo, job = _job(env)
    result = scan(env, wo, _blank_label_text(job, "Zenith Demo Medical"))
    assert result["decoded"]["revision_code"] is not None  # the revision code itself is genuine
    assert result["outcome"] == "HOLD" and "ARTWORK_MISMATCH" in codes(result), result


def test_3_photo_like_capture_requires_review(env: Env) -> None:
    wo, job = _job(env)
    img = _render(job)
    padded = Image.new("RGB", (img.width + 200, img.height), "white")
    padded.paste(img, (100, 0))
    _assert_review(scan(env, wo, _png(padded), "png"))


def test_4_rotated_capture_requires_review(env: Env) -> None:
    wo, job = _job(env)
    rotated = _render(job).rotate(90, expand=True, fillcolor="white")
    _assert_review(scan(env, wo, _png(rotated), "png"))


def test_5_cropped_capture_requires_review(env: Env) -> None:
    wo, job = _job(env)
    img = _render(job)
    cropped = img.crop((0, 0, img.width - img.width // 10, img.height))
    _assert_review(scan(env, wo, _png(cropped), "png"))


def test_10_wrong_production_data_with_correct_artwork_is_held(env: Env) -> None:
    wo, job = _job(env)
    other = work_order(env, "2026-11-21", lot="LOT-999").json()["work_order_id"]
    result = scan(env, other, job)
    assert result["artwork"]["status"] == "MATCH"  # the artwork itself is right
    assert result["outcome"] == "HOLD" and "LOT_MISMATCH" in codes(result), result


def test_review_outcome_is_its_own_audit_event(env: Env) -> None:
    wo, job = _job(env)
    rotated = _render(job).rotate(90, expand=True, fillcolor="white")
    scan(env, wo, job)
    scan(env, wo, _png(rotated), "png")
    env.as_user("qa")
    kinds = [e["event_type"] for e in env.c.get(f"/api/v1/work-orders/{wo}").json()["events"]]
    assert kinds == ["WORK_ORDER_CREATED", "PACK_ACCEPTED", "PACK_REVIEW_REQUIRED"]
    assert env.c.get("/api/v1/audit/verify-chain").json()["ok"] is True
