"""FR-46 (ADR-030): artwork comparison through the API. Signed-in users only; the approved side is
an upload or a released LabelTwin revision; advisory; audited; uploads are never stored."""

import base64
import json
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select

from labeltwin.authoring.render import RenderedLabel, render_label
from labeltwin.authoring.slots import plan_variant
from labeltwin.compiler.model import RuleSet, VariantContext
from labeltwin.compiler.simulate import compile_variant
from labeltwin.evaluation import mutations as M
from labeltwin.rules.loader import Dataset
from labeltwin_api.db import models as m
from tests.integration.conftest import Env
from tests.integration.test_governance_api import release, to_approved
from tests.integration.test_upload_check_api import SKU, todays_label

URL = "/api/v1/compliance/compare-artwork"


def b64(pdf: bytes) -> str:
    return base64.b64encode(pdf).decode()


def todays_render(ds: Dataset) -> tuple[RenderedLabel, str]:
    """Today's label with its layout (to inject faults) and the barcode's HRI."""
    ctx = VariantContext(SKU, "unit", "US", "en")
    on = datetime.now(UTC).date()
    compiled = compile_variant(ds.family, ds.baseline.revision, ctx, RuleSet.active(ds.rules), on)
    facts = ds.family.fact_view(SKU, ds.baseline.revision, "unit")
    plan = plan_variant(ds, ds.family, compiled, facts)
    hri = next(s.text for s in plan.slots if s.kind == "barcode")
    return render_label(plan, ds.templates["unit"]), hri


def events(e: Env) -> list[dict[str, Any]]:
    with e.db() as s:
        rows = s.scalars(
            select(m.AuditEvent).where(m.AuditEvent.event_type == "ARTWORK_COMPARED")
        ).all()
        out = []
        for r in rows:
            p = r.canonical_payload_json
            out.append({"actor": r.actor_id, **(json.loads(p) if isinstance(p, str) else p)})
    return out


def test_sign_in_required(env: Env, base_ds: Dataset) -> None:
    pdf, _ = todays_label(base_ds)
    r = env.c.post(URL, json={"approved_file_b64": b64(pdf), "revised_file_b64": b64(pdf)})
    assert r.status_code == 401


def test_two_uploads_are_compared_audited_and_not_stored(env: Env, base_ds: Dataset) -> None:
    label, hri = todays_render(base_ds)
    pdf = label.pdf
    revised = M.drop_pi(pdf, label.layout, hri)
    env.as_user("auditor")
    r = env.c.post(URL, json={"approved_file_b64": b64(pdf), "revised_file_b64": b64(revised)})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["verdict"] == "DIFFERENCES_FOUND"
    assert {c["code"] for c in body["changes"]} == {"BARCODE_CHANGED"}
    assert body["approved_source"] == {"kind": "upload", "revision_id": None}
    for key in ("approved_overlay_png_b64", "revised_overlay_png_b64"):
        assert base64.b64decode(body[key])[:8] == b"\x89PNG\r\n\x1a\n"
    assert "not an approval" in body["notice"]

    (ev,) = events(env)
    assert ev["actor"] == "auditor" and ev["verdict"] == "DIFFERENCES_FOUND"
    assert ev["approved_sha256"] == body["approved_sha256"]
    assert ev["revised_sha256"] == body["revised_sha256"]
    assert ev["change_codes"] == ["BARCODE_CHANGED"] and ev["approved_revision_id"] is None
    for sha in (body["approved_sha256"], body["revised_sha256"]):
        digest = sha.split(":")[-1]
        assert [p for p in env.store_root.rglob("*") if p.is_file() and digest in p.name] == []


def test_revised_upload_against_a_released_revision(env: Env) -> None:
    _, rid, _ = to_approved(env)
    assert release(env, rid).status_code == 200
    env.as_user("engineer")
    released = env.c.get(f"/api/v1/labels/{rid}/artwork").content
    same = env.c.post(URL, json={"approved_revision_id": rid, "revised_file_b64": b64(released)})
    assert same.status_code == 200, same.text
    body = same.json()
    assert body["verdict"] == "NO_DIFFERENCES_FOUND", body["changes"]
    assert body["approved_source"] == {"kind": "revision", "revision_id": rid}
    assert events(env)[-1]["approved_revision_id"] == rid


def test_bad_requests_are_refused(env: Env, base_ds: Dataset) -> None:
    pdf, _ = todays_label(base_ds)
    _, draft_rid, _ = to_approved(env)  # approved but not released
    env.as_user("engineer")
    both = env.c.post(
        URL,
        json={
            "approved_file_b64": b64(pdf),
            "approved_revision_id": draft_rid,
            "revised_file_b64": b64(pdf),
        },
    )
    assert both.status_code == 422
    neither = env.c.post(URL, json={"revised_file_b64": b64(pdf)})
    assert neither.status_code == 422
    unreleased = env.c.post(
        URL, json={"approved_revision_id": draft_rid, "revised_file_b64": b64(pdf)}
    )
    assert unreleased.status_code == 409, unreleased.text
    assert unreleased.json()["error"]["code"] == "NOT_RELEASED"
    missing = env.c.post(
        URL, json={"approved_revision_id": "rev-nope", "revised_file_b64": b64(pdf)}
    )
    assert missing.status_code == 404
    not_pdf = env.c.post(
        URL, json={"approved_file_b64": b64(pdf), "revised_file_b64": b64(b"plain text")}
    )
    assert not_pdf.status_code == 422 and not_pdf.json()["error"]["code"] == "BAD_FILE"
    bad_b64 = env.c.post(URL, json={"approved_file_b64": "%%%", "revised_file_b64": b64(pdf)})
    assert bad_b64.status_code == 422 and bad_b64.json()["error"]["code"] == "BAD_FILE"
    assert events(env) == []
