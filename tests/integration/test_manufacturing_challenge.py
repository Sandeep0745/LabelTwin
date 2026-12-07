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


def test_capture_conditions_are_frozen_validated_and_scored(tmp_path):
    """Phase 3: photographs carry who/what/how they were captured; conditions are only for printed
    captures, are frozen with the manifest, and results are grouped by condition."""
    Image.new("RGB", (8, 8)).save(tmp_path / "a.png")
    Image.new("RGB", (9, 9)).save(tmp_path / "b.png")
    csv_path = tmp_path / "cases.csv"
    cols = [*challenge.COLUMNS, "captured_by", "device", "lighting", "glare"]
    with csv_path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        w.writerow(
            ["P1", "correct", "printed_capture", *(["a.png"] * 3), "T-01", "phone", "dim", ""]
        )
        w.writerow(
            [
                "P2",
                "lot_mismatch",
                "printed_capture",
                *(["b.png"] * 3),
                "T-01",
                "phone",
                "office",
                "yes",
            ]
        )
    frozen = tmp_path / "c.zip"
    pin = challenge.freeze(csv_path, frozen, "wo-demo", "tester", "independent")
    manifest, _ = challenge.load(frozen, pin)
    assert manifest["cases"][0]["conditions"] == {
        "captured_by": "T-01",
        "device": "phone",
        "lighting": "dim",
    }
    assert manifest["cases"][1]["conditions"]["glare"] == "yes"

    bad = {**manifest, "cases": [{**manifest["cases"][0], "source": "digital"}]}
    with pytest.raises(ValueError, match="printed captures only"):
        challenge.validate_manifest(bad)
    bad = {**manifest, "cases": [{**manifest["cases"][0], "conditions": {"weather": "x"}}]}
    with pytest.raises(ValueError, match="invalid capture conditions"):
        challenge.validate_manifest(bad)

    rows = [
        dict(
            fault_class="correct",
            conditions={"lighting": "dim"},
            line={"outcome": "ACCEPT"},
            ocr={"outcome": "ACCEPT"},
        ),
        dict(
            fault_class="lot_mismatch",
            conditions={"lighting": "office"},
            line={"outcome": "HOLD"},
            ocr={"outcome": "ACCEPT"},
        ),
    ]
    m = challenge.metrics(rows)
    assert m["by_capture_condition"]["lighting"] == {
        "dim": {"cases": 1, "line_correct": 1},
        "office": {"cases": 1, "line_correct": 1},
    }


def test_wrong_header_is_still_refused(tmp_path):
    Image.new("RGB", (8, 8)).save(tmp_path / "a.png")
    csv_path = tmp_path / "cases.csv"
    with csv_path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow([*challenge.COLUMNS, "weather"])
        w.writerow(["P1", "correct", "printed_capture", *(["a.png"] * 3), "rain"])
    with pytest.raises(ValueError, match="expected CSV header"):
        challenge.freeze(csv_path, tmp_path / "c.zip", "wo-demo", "t", "independent")
