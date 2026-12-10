"""FR-49 (ADR-033): release risk ranking through the API. Signed-in users only; read-only (no
ledger event); every variant scored from the same signals the release gate and the source re-check
use; the answer says it is a rule-based triage order, not machine learning or a probability."""

from typing import Any

from sqlalchemy import func, select

from labeltwin_api.db import models as m
from tests.integration.conftest import Env

BASE = "/api/v1/release-risk"
VID = "CVC-7020-20-1L:unit:US-en"


def ledger_size(e: Env) -> int:
    with e.db() as s:
        return int(s.scalar(select(func.count()).select_from(m.AuditEvent)) or 0)


def variant_ids(e: Env) -> set[str]:
    with e.db() as s:
        return set(s.scalars(select(m.LabelVariant.id)).all())


def signal(row: dict[str, Any], code: str) -> dict[str, Any] | None:
    return next((s for s in row["signals"] if s["code"] == code), None)


def test_sign_in_required(env: Env) -> None:
    assert env.c.get(BASE).status_code == 401


def test_every_variant_is_scored_consistently_and_read_only(env: Env) -> None:
    env.as_user("auditor")
    before = ledger_size(env)
    r = env.c.get(BASE)
    assert r.status_code == 200, r.text
    body = r.json()
    rows = body["variants"]
    assert {v["variant_id"] for v in rows} == variant_ids(env)
    assert [v["rank"] for v in rows] == list(range(1, len(rows) + 1))
    assert [v["score"] for v in rows] == sorted((v["score"] for v in rows), reverse=True)
    weights = body["policy"]["signals"]
    for v in rows:
        assert v["score"] == sum(s["points"] for s in v["signals"]), v["variant_id"]
        for s in v["signals"]:
            w = weights[s["code"]]
            assert s["points"] == min(s["count"] * w["points"], w["cap"])
        high, medium = body["policy"]["bands"]["high"], body["policy"]["bands"]["medium"]
        band = "HIGH" if v["score"] >= high else "MEDIUM" if v["score"] >= medium else "LOW"
        assert v["band"] == band
    skus = {s["sku"]: s for s in body["skus"]}
    assert set(skus) == {v["sku"] for v in rows}
    for sku, s in skus.items():
        assert s["max_score"] == max(v["score"] for v in rows if v["sku"] == sku)
    assert body["policy"]["reviewer_kind"] == "ai_provisional"
    assert "not machine learning" in body["notice"] and "not a probability" in body["notice"]
    assert ledger_size(env) == before  # read-only


def test_look_alike_siblings_come_from_the_family_facts(env: Env) -> None:
    """The four catheter SKUs form a 2 x 2 grid (length 15/20 cm x 1/3 lumens): each pack has
    exactly two siblings differing in one fact; the diagonal one differs in two, so it is not
    listed."""
    env.as_user("engineer")
    rows = {v["variant_id"]: v for v in env.c.get(BASE).json()["variants"]}
    s = signal(rows["CVC-7020-15-1L:unit:US-en"], "LOOK_ALIKE_SIBLING")
    assert s is not None and s["count"] == 2
    assert [i.split(":")[0] for i in s["items"]] == ["CVC-7020-15-3L", "CVC-7020-20-1L"]
    assert "lumen_count" in s["items"][0] and "length_cm" in s["items"][1]


def test_a_source_recheck_raises_the_risk_of_the_labels_it_touches(env: Env) -> None:
    """Link to FR-48: after a re-check flags US-RX-ONLY, every US catheter label gains the
    SOURCE_CHANGED_RULE signal (and says the compared version was SIMULATED); EU labels do not."""
    env.as_user("engineer")
    before = {v["variant_id"]: v for v in env.c.get(BASE).json()["variants"]}
    assert not any(signal(v, "SOURCE_CHANGED_RULE") for v in before.values())
    assert env.c.post(
        "/api/v1/regulatory-sources/recheck", json={"source": "ecfr-21-801"}
    ).is_success
    body = env.c.get(BASE).json()
    after = {v["variant_id"]: v for v in body["variants"]}
    points = body["policy"]["signals"]["SOURCE_CHANGED_RULE"]["points"]
    for vid, v in after.items():
        s = signal(v, "SOURCE_CHANGED_RULE")
        if vid.startswith("CVC-7020") and ":US-" in vid:
            assert s is not None and s["count"] == 1, vid
            assert "US-RX-ONLY@1.0" in s["items"][0] and "SIMULATED" in s["items"][0]
            assert v["score"] == before[vid]["score"] + points
        else:
            assert s is None, vid
    assert body["inputs"]["source_rechecks"][0]["rules_to_review"] == [
        "US-METHOD-OF-USE@1.0",  # proposed 10 Dec, cites 801.109 too
        "US-RX-ONLY@1.0",
    ]


def test_latest_verification_feeds_the_verifier_signals(env: Env) -> None:
    env.as_user("engineer")
    rid = env.c.post("/api/v1/labels/draft", json={"variant_id": VID}).json()["revision_id"]
    assert env.c.post(f"/api/v1/labels/{rid}/verify").status_code == 200
    found = env.c.get(f"/api/v1/labels/{rid}/findings").json()["findings"]
    row = next(v for v in env.c.get(BASE).json()["variants"] if v["variant_id"] == VID)
    assert row["latest_revision"]["id"] == rid
    for code, severity in (("VERIFIER_BLOCKING", "blocking"), ("VERIFIER_REVIEW", "review")):
        expected = sum(f["severity"] == severity for f in found)
        s = signal(row, code)
        assert (s["count"] if s else 0) == expected


def test_product_filter(env: Env) -> None:
    env.as_user("engineer")
    r = env.c.get(BASE, params={"product": "CVC-7020"})
    assert r.status_code == 200
    assert all(v["variant_id"].startswith("CVC-7020") for v in r.json()["variants"])
    assert env.c.get(BASE, params={"product": "NOPE"}).status_code == 404
