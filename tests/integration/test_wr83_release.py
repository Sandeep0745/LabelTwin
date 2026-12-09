"""Exercise the WR-83 lot challenge through authenticated review and release endpoints."""

import hashlib
import io
import json
import zipfile
from dataclasses import replace
from pathlib import Path

import pytest

from labeltwin.domain.catalog import BaselineLabels, ProductFamily
from labeltwin.evidence.pack import verify_pack
from labeltwin.rules.loader import load_dataset, load_yaml
from labeltwin_api.db.models import LabelRevision
from tests.conftest import idem
from tests.integration.test_governance_api import reasons, release, sign

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def base_ds():
    folder = ROOT / "tests/fixtures/wr83_rename"
    return replace(
        load_dataset(),
        family=ProductFamily.model_validate(load_yaml(folder / "family.yaml")),
        baseline=BaselineLabels.model_validate(load_yaml(folder / "baseline.yaml")),
    )


def test_wr83_lot_review_and_release(env):
    case = json.loads((ROOT / "tests/fixtures/printed_impact_challenge/cases.json").read_text())[
        "cases"
    ][0]
    expected = {vid: group["fields"] for group in case["expected"] for vid in group["ids"]}
    # The 1 Dec record describes render-0.2.0; this one is the same frozen cases on the redrawn
    # symbols (ADR-038).
    record = ROOT / "docs/reviews/2026-12-07-printed-impact-redrawn-symbols.json"
    evidence = json.loads(record.read_text(encoding="utf-8"))
    rows = {r["variant"]: r for r in evidence["current"]["variants"] if r["case"] == case["id"]}
    env.as_user("engineer")
    prior = {}
    for vid, row in rows.items():
        env.as_user("engineer")
        draft = env.c.post("/api/v1/labels/draft", json={"variant_id": vid}).json()
        rid = draft["revision_id"]
        verified = env.c.post(f"/api/v1/labels/{rid}/verify").json()
        artifact = verified["artifact_hash"]
        assert artifact == row["pdf_before"]
        assert sign(env, "ra", rid, artifact).json()["status"] == "PENDING_QA"
        assert sign(env, "qa", rid, artifact).json()["status"] == "APPROVED"
        assert release(env, rid).json()["status"] == "RELEASED"
        prior[vid] = (rid, env.c.get(f"/api/v1/labels/{rid}/artwork").content)
    env.as_user("engineer")
    payload = {"change": case["change"], "effective_at": "2026-11-25T00:00:00Z"}
    response = env.c.post("/api/v1/changes/simulate", json={**payload, "product_id": "WR-83"})
    assert response.status_code == 201, response.text
    report = response.json()
    assert {v["variant_id"]: v["printed_changes"] for v in report["affected"]} == expected
    assert set(report["unaffected_variant_ids"]) == rows.keys() - expected.keys()
    cid = report["change_id"]
    assert env.c.post(f"/api/v1/changes/{cid}/commit", headers=idem()).status_code == 200
    drafts = env.c.post(f"/api/v1/changes/{cid}/draft-labels").json()["revisions"]
    assert {r["variant_id"] for r in drafts} == expected.keys()
    artwork: dict[str, bytes] = {}
    for draft in drafts:
        vid, rid = draft["variant_id"], draft["revision_id"]
        env.as_user("engineer")
        verified = env.c.post(f"/api/v1/labels/{rid}/verify").json()
        assert verified["status"] == "PENDING_RA", verified
        pdf = env.c.get(f"/api/v1/labels/{rid}/artwork").content
        assert (
            "sha256:" + hashlib.sha256(pdf).hexdigest()
            == rows[vid]["pdf_after"]
            != rows[vid]["pdf_before"]
        )
        assert reasons(release(env, rid))
        old_id, old_pdf = prior[vid]
        assert env.c.get(f"/api/v1/labels/{old_id}/artwork").content == old_pdf != pdf
        with env.db() as session:
            assert session.get(LabelRevision, f"{vid}@C").status == "APPROVED_BASELINE"
        artifact = verified["artifact_hash"]
        assert sign(env, "ra", rid, artifact).json()["status"] == "PENDING_QA"
        assert sign(env, "qa", rid, artifact).json()["status"] == "APPROVED"
        artwork[rid] = pdf
    # ADR-037: pack levels of one SKU from this change release together, so release after all
    # drafts are signed; a level released with its sibling is not released twice.
    released: set[str] = set()
    for draft in drafts:
        rid = draft["revision_id"]
        if rid not in released:
            r = release(env, rid)
            assert r.json()["status"] == "RELEASED", r.text
            released |= {rid, *r.json()["released_with"]}
        pdf = artwork[rid]
        pack = env.c.get(f"/api/v1/evidence/{rid}/download").content
        assert verify_pack(pack) == []
        with zipfile.ZipFile(io.BytesIO(pack)) as archive:
            assert archive.read("artwork/label.pdf") == pdf
            assert cid in archive.read("change/eco.json").decode()
            assert {a["role"] for a in json.loads(archive.read("governance/approvals.json"))} == {
                "RA",
                "QA",
            }
    assert env.c.get(f"/api/v1/changes/{cid}/impact").json()["status"] == "RELEASED"
    for vid in report["unaffected_variant_ids"]:
        old_id, old_pdf = prior[vid]
        assert env.c.get(f"/api/v1/labels/{old_id}").json()["status"] == "RELEASED"
        assert env.c.get(f"/api/v1/labels/{old_id}/artwork").content == old_pdf
    assert env.c.get("/api/v1/audit/verify-chain").json()["ok"]
