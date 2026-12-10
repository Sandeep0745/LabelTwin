"""FR-79 (ADR-049): pictures and sample files through the API."""

import base64
import json
from typing import Any

from sqlalchemy import func, select

from labeltwin_api.db import models as m
from tests.integration.conftest import Env

VID = "CVC-7020-20-1L:unit:US-en"
SAMPLES = "/api/v1/compliance/samples"


def _get(env: Env, path: str) -> bytes:
    r = env.c.get(f"{SAMPLES}/{path}", params={"variant_id": VID})
    assert r.status_code == 200, r.text
    return bytes(r.content)


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


def test_check_samples_give_the_result_they_promise(env: Env) -> None:
    assert env.c.get(SAMPLES).status_code == 401
    env.as_user("auditor")
    ids = [s["id"] for s in env.c.get(SAMPLES).json() if s["use"] == "check"]
    expected: dict[str, tuple[str, str, int]] = {
        "correct-pdf": ("pdf", "REVIEW_REQUIRED", 0),  # 10 Dec: 801.109(b)(2) gap is named
        "missing-pdf": ("pdf", "BLOCKED", 1),
        "correct-photo": ("picture", "REVIEW_REQUIRED", 0),
        "symbol-png": ("picture", "REVIEW_REQUIRED", 1),
        "product-photo": ("picture", "BLOCKED", 1),
    }
    assert ids == list(expected)
    for name, (kind, verdict, wrong) in expected.items():
        data = _get(env, name)
        body: dict[str, Any] = env.c.post(
            "/api/v1/compliance/check-upload", json={"variant_id": VID, "file_b64": _b64(data)}
        ).json()
        assert (body["file_kind"], body["verdict"]) == (kind, verdict), name
        assert sum(e["status"] in ("MISSING", "MISMATCH") for e in body["elements"]) == wrong, name
        assert base64.b64decode(body["page_png_b64"]).startswith(b"\x89PNG")
        assert {k["element_key"] for k in body["marks"]} == {
            e["element_key"] for e in body["elements"]
        }
        assert all(0 <= v <= 1 for k in body["marks"] for v in k["box"])
        assert "not a compliance determination" in body["notice"]
    with env.db() as s:
        events = s.scalars(select(m.AuditEvent.canonical_payload_json)).all()
        kinds = [(json.loads(e) if isinstance(e, str) else e).get("file_kind") for e in events]
    assert kinds.count("picture") == 3 and kinds.count("pdf") == 2


def test_compare_samples_give_the_result_they_promise(env: Env) -> None:
    env.as_user("engineer")
    approved = _get(env, "approved")
    ids = [s["id"] for s in env.c.get(SAMPLES).json() if s["use"] == "compare"]
    found = {}
    for name in ids:
        body: dict[str, Any] = env.c.post(
            "/api/v1/compliance/compare-artwork",
            json={
                "approved_file_b64": _b64(approved),
                "revised_file_b64": _b64(_get(env, name)),
            },
        ).json()
        found[name] = sorted(c["code"] for c in body["changes"])
        for side in ("approved", "revised"):
            assert base64.b64decode(body[f"{side}_page_png_b64"]).startswith(b"\x89PNG")
    assert found["same-png"] == []
    assert found["symbol-jpg"] == ["GRAPHIC_CHANGED"]
    several = ["GRAPHIC_CHANGED", "TEXT_CHANGED", "TEXT_CHANGED", "TEXT_MOVED", "TEXT_REMOVED"]
    assert found["edited-pdf"] == several
    assert found["edited-photo"] == several


def test_samples_are_made_on_request_and_leave_no_trace(env: Env) -> None:
    env.as_user("engineer")
    with env.db() as s:
        before = s.scalar(select(func.count()).select_from(m.AuditEvent))
    _get(env, "edited-photo")
    assert env.c.get(f"{SAMPLES}/nothing", params={"variant_id": VID}).status_code == 404
    unknown = env.c.get(f"{SAMPLES}/correct-pdf", params={"variant_id": "NOPE:unit:US-en"})
    assert unknown.status_code == 404
    with env.db() as s:
        assert s.scalar(select(func.count()).select_from(m.AuditEvent)) == before
    broken = env.c.post(
        "/api/v1/compliance/check-upload",
        json={"variant_id": VID, "file_b64": _b64(b"\x89PNG\r\n\x1a\nbroken")},
    )
    assert broken.status_code == 422 and broken.json()["error"]["code"] == "BAD_FILE"
