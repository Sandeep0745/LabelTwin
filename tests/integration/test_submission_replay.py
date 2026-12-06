"""Replay the submission through public endpoints using an isolated seeded database."""

import base64
import io
import json
import os
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from labeltwin.domain.hashing import bytes_hash
from labeltwin.evidence.pack import verify_pack
from tests.integration.test_governance_api import release, sign
from tests.integration.test_line_check import print_job, scan, work_order
from tests.integration.test_sibling_impact import DEFAULT, PATH


def test_submission_replay(env):
    env.as_user("engineer")
    proposal = env.c.post(PATH, json=DEFAULT).json()
    sku = proposal["candidate"]["sku"]
    sibling = proposal["siblings"][0]["proof"]["sku"]
    url = f"{PATH}/{proposal['proposal_id']}/designs"
    comparison = env.c.get(url, params={"sibling": sibling}).json()
    choice = dict(
        option="new_only",
        sibling=sibling,
        reason="Emphasize 9 Fr on the new pouch.",
        comparison_hash=comparison["comparison_hash"],
    )
    decision = env.c.post(url + "/select", json=choice).json()
    rev = decision["revisions"][0]
    rid = rev["revision_id"]
    digest = decision["accepted_hashes"][rev["variant_id"]]
    assert comparison["proofs"]["new_large"]["pdf_hash"] == digest
    assert env.c.post(f"/api/v1/labels/{rid}/verify").json()["artifact_hash"] == digest
    assert sign(env, "ra", rid, digest).json()["status"] == "PENDING_QA"
    assert sign(env, "qa", rid, digest).json()["status"] == "APPROVED"
    assert release(env, rid).json()["status"] == "RELEASED"
    order = work_order(env, datetime.now(UTC).date().isoformat(), sku=sku).json()
    assert order["expected_revision_id"] == rid and order["artifact_hash"] == digest
    wo = order["work_order_id"]
    capture = print_job(env, wo)
    result = scan(env, wo, capture)
    assert result["outcome"] == "ACCEPT", result
    assert result["decoded"]["revision_code"]["revision_id"] == rid
    # The released 9 Fr pouch is readable but belongs outside the 7 Fr carton.
    env.as_user("engineer")
    shelf_vid = f"{sibling}:shelf:US-en"
    shelf_rev = env.c.post("/api/v1/labels/draft", json={"variant_id": shelf_vid}).json()[
        "revision_id"
    ]
    shelf_hash = env.c.post(f"/api/v1/labels/{shelf_rev}/verify").json()["artifact_hash"]
    sign(env, "ra", shelf_rev, shelf_hash)
    sign(env, "qa", shelf_rev, shelf_hash)
    assert release(env, shelf_rev).json()["status"] == "RELEASED"
    shelf = work_order(env, order["effective_date"], sku=sibling, pack_level="shelf").json()
    carton = print_job(env, shelf["work_order_id"])

    def upload(pdf):
        return {"kind": "pdf", "file_b64": base64.b64encode(pdf).decode()}

    pair = env.c.post(
        f"/api/v1/work-orders/{shelf['work_order_id']}/pair-scan",
        json={"pouch": upload(capture), "carton": upload(carton), "capture_source": "digital"},
    ).json()
    # ADR-037 (b): the 7 Fr carton's own pouch has no released artwork here (seed revision C
    # only), so the pouch revision cannot be confirmed either.
    assert pair["outcome"] == "HOLD", pair
    assert pair["reasons"] == ["POUCH_GTIN_MISMATCH", "POUCH_REVISION_UNAVAILABLE"], pair
    env.as_user("qa")
    pack = env.c.get(f"/api/v1/evidence/{rid}/download").content
    assert verify_pack(pack) == []
    with zipfile.ZipFile(io.BytesIO(pack)) as z:
        assert bytes_hash(z.read("artwork/label.pdf")) == digest
        events = json.loads(z.read("manufacturing/work_orders.json"))
        assert [e["event_type"] for e in events] == ["WORK_ORDER_CREATED", "PACK_ACCEPTED"]
        assert events[-1]["payload"]["decoded"] == result["decoded"]
        linked = json.loads(z.read("manufacturing/pair_checks.json"))
        assert [e["payload"] for e in linked] == [pair]
        assert events[-1]["payload"]["pack_sha256"] == bytes_hash(capture)
    if output := os.getenv("VARIANTSAFE_REPLAY_OUTPUT"):
        path = Path(output)
        path.mkdir(parents=True, exist_ok=False)
        (path / "VariantSafe-release.zip").write_bytes(pack)
        (path / "scanned-print-job.pdf").write_bytes(capture)
