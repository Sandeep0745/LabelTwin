"""FR-45 (ADR-029): the upload check through the API. Signed-in users only; advisory; audited;
the uploaded file is never stored; requirements can be taken as of a change."""

import base64
import json
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select

from labeltwin.authoring.render import render_label
from labeltwin.authoring.slots import DEMO_PRODUCTION, plan_variant
from labeltwin.compiler.model import RuleSet, VariantContext
from labeltwin.compiler.simulate import compile_variant
from labeltwin.rules.loader import Dataset
from labeltwin_api.db import models as m
from tests.integration.conftest import Env
from tests.integration.test_governance_api import DEMO_A
from tests.integration.test_rolling_baseline import A_ON, simulate

SKU = "CVC-7020-20-1L"
VID = f"{SKU}:unit:US-en"
URL = "/api/v1/compliance/check-upload"


def todays_label(ds: Dataset) -> tuple[bytes, str]:
    """The label as required today (seeded state), rendered by the core; returns (pdf, expiry)."""
    ctx = VariantContext(SKU, "unit", "US", "en")
    on = datetime.now(UTC).date()
    compiled = compile_variant(ds.family, ds.baseline.revision, ctx, RuleSet.active(ds.rules), on)
    facts = ds.family.fact_view(SKU, ds.baseline.revision, "unit")
    plan = plan_variant(ds, ds.family, compiled, facts)
    expiry = DEMO_PRODUCTION.expiry(facts["shelf_life_months"]).isoformat()
    return render_label(plan, ds.templates["unit"]).pdf, expiry


def post(e: Env, pdf: bytes, **kw: Any) -> Any:
    body = {"variant_id": VID, "file_b64": base64.b64encode(pdf).decode(), **kw}
    return e.c.post(URL, json=body)


def statuses(body: dict[str, Any]) -> dict[str, str]:
    return {x["element_key"]: x["status"] for x in body["elements"]}


def test_sign_in_required(env: Env, base_ds: Dataset) -> None:
    pdf, _ = todays_label(base_ds)
    assert post(env, pdf).status_code == 401


def test_clean_upload_is_checked_audited_and_not_stored(env: Env, base_ds: Dataset) -> None:
    pdf, expiry = todays_label(base_ds)
    env.as_user("auditor")  # any signed-in role may check a file
    r = post(env, pdf, lot=DEMO_PRODUCTION.lot, expiry=expiry)
    assert r.status_code == 200, r.text
    body = r.json()
    # 10 Dec: the proposed 801.109(b)(2) rule is named as a known gap on US labels
    assert body["verdict"] == "REVIEW_REQUIRED", body["findings"]
    assert set(statuses(body).values()) == {"FOUND"}
    assert body["context"] == {"sku": SKU, "pack_level": "unit", "market": "US", "language": "en"}
    assert "not a compliance determination" in body["notice"]
    rx = next(x for x in body["elements"] if x["element_key"] == "RX_STATEMENT")
    assert rx["rules"] and all(x["citation"] for x in rx["rules"])

    with env.db() as s:
        events = s.scalars(
            select(m.AuditEvent).where(m.AuditEvent.event_type == "UPLOAD_CHECKED")
        ).all()
    assert len(events) == 1 and events[0].actor_id == "auditor"
    payload = events[0].canonical_payload_json
    payload = json.loads(payload) if isinstance(payload, str) else payload
    assert payload["file_sha256"] == body["file_sha256"]
    assert payload["verdict"] == "REVIEW_REQUIRED" and payload["variant_id"] == VID
    # Never stored: no file in the artifact store carries the upload's hash.
    digest = body["file_sha256"].split(":")[-1]
    stored = [p for p in env.store_root.rglob("*") if p.is_file() and digest in p.name]
    assert stored == []


def test_old_artwork_checked_against_a_change(env: Env, base_ds: Dataset) -> None:
    """Requirements as of change A: the new MR Conditional elements are MISSING."""
    pdf, expiry = todays_label(base_ds)
    change = simulate(env, DEMO_A, A_ON)
    r = post(env, pdf, change_id=change["change_id"], lot=DEMO_PRODUCTION.lot, expiry=expiry)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["verdict"] == "BLOCKED" and body["change_id"] == change["change_id"]
    got = statuses(body)
    assert got["MR_CONDITIONAL_SYMBOL"] == "MISSING"
    assert got["MR_CONDITIONS_STATEMENT"] == "MISSING"
    assert "MR_UNSAFE" in {f["element_key"] for f in body["findings"]}


def test_bad_requests_are_refused(env: Env, base_ds: Dataset) -> None:
    pdf, _ = todays_label(base_ds)
    env.as_user("engineer")
    unknown = post(env, pdf, variant_id="NOPE:unit:US-en")
    assert unknown.status_code == 404, unknown.text
    bad_b64 = env.c.post(URL, json={"variant_id": VID, "file_b64": "%%%"})
    assert bad_b64.status_code == 422 and bad_b64.json()["error"]["code"] == "BAD_FILE"
    not_pdf = post(env, b"hello, I am not a PDF")
    assert not_pdf.status_code == 422 and not_pdf.json()["error"]["code"] == "BAD_FILE"
    too_big = post(env, b"%PDF-" + b"0" * (8 * 1024 * 1024))
    assert too_big.status_code == 422
    bad_lot = post(env, pdf, lot="has space")
    assert bad_lot.status_code == 422
    missing_change = post(env, pdf, change_id="chg-does-not-exist")
    assert missing_change.status_code == 404
    with env.db() as s:
        assert not s.scalars(
            select(m.AuditEvent).where(m.AuditEvent.event_type == "UPLOAD_CHECKED")
        ).all()
