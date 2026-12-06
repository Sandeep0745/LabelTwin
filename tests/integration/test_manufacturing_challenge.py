import csv
import json
from zipfile import ZipFile

import httpx
import pytest
from PIL import Image
from scripts import manufacturing_challenge as challenge

from labeltwin.domain.hashing import content_hash
from labeltwin.evidence.pack import build_pack
from labeltwin.governance.ledger import GENESIS, LedgerEvent, chain_hash


def test_replay_resumes_only_tagged_cases_and_incomplete_score(tmp_path):
    Image.new("RGB", (8, 8)).save(tmp_path / "capture.png")
    csv_path = tmp_path / "cases.csv"
    with csv_path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(challenge.COLUMNS)
        writer.writerow(["A", "correct", "digital", *(["capture.png"] * 3)])
    frozen = tmp_path / "challenge.zip"
    pin = challenge.freeze(csv_path, frozen, "wo-demo", "fixture", "team_fixture")
    manifest, assets = challenge.load(frozen, pin)
    with pytest.raises(ValueError, match="manifest hash"):
        challenge.load(frozen, "wrong pin")
    with ZipFile(frozen) as src, ZipFile(tmp_path / "changed.zip", "w") as dst:
        for name in src.namelist():
            dst.writestr(name, src.read(name) if name == "manifest.json" else b"changed")
    with pytest.raises(ValueError, match="capture hash"):
        challenge.load(tmp_path / "changed.zip", pin)

    hashes = {s: next(iter(assets)) for s in challenge.SLOTS}
    payload = dict(input_hashes=hashes, capture_source="digital")
    events = [dict(event_type="PAIR_ACCEPT", payload=payload)]

    def handle(request):
        if request.method == "GET":
            return httpx.Response(200, json=dict(events=events))
        body = json.loads(request.content)
        assert set(body) == {*challenge.SLOTS, "capture_source", "challenge_case_hash"}
        assert body["challenge_case_hash"] == content_hash([pin, "A"])
        result = dict(**payload, challenge_case_hash=body["challenge_case_hash"])
        events.append(dict(event_type="PAIR_ACCEPT", payload=result))
        return httpx.Response(200, json=result)

    with httpx.Client(transport=httpx.MockTransport(handle), base_url="http://test") as client:
        challenge.replay(client, manifest, assets)
        challenge.replay(client, manifest, assets)
    assert len(events) == 2

    order = LedgerEvent(
        1,
        "wo:wo-demo",
        "qa",
        "WORK_ORDER_CREATED",
        dict(work_order_id="wo-demo", contents={"sku": "S"}),
        "2026-01-01",
    )
    scan = LedgerEvent(2, order.entity_ref, "operator", "PAIR_ACCEPT", payload, order.created_at)
    rows = []
    previous = GENESIS
    for event in (order, scan):
        digest = chain_hash(previous, event)
        rows.append(dict(**event.canonical(), previous_hash=previous, event_hash=digest))
        previous = digest

    def evidence():
        return build_pack({"manufacturing/work_orders.json": json.dumps(rows).encode()}, {})

    result = challenge.score(manifest, assets, evidence())
    assert result["status"] == "INCOMPLETE" and result["missing"] == ["A"]
    assert result["summary"] is None and result["by_class"] == {}
    rows[1]["event_hash"] = GENESIS
    with pytest.raises(ValueError, match="event hash"):
        challenge.score(manifest, assets, evidence())
