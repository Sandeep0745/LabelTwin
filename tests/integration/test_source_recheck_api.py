"""FR-48 (ADR-032): source re-check through the API. Signed-in users only; the saved snapshots are
read, never changed; one SOURCE_RECHECKED ledger event per re-check; affected labels come from the
compiler (rules in effect today), not from the old labels."""

import json
from typing import Any

from sqlalchemy import select

from labeltwin.rules.loader import DATA_DIR, Dataset
from labeltwin_api.db import models as m
from labeltwin_api.seed import add_ruler
from tests.integration.conftest import Env

BASE = "/api/v1/regulatory-sources"
SIMULATED = "2026-12-05-SIMULATED.json"


def events(e: Env) -> list[m.AuditEvent]:
    with e.db() as s:
        return list(
            s.scalars(select(m.AuditEvent).where(m.AuditEvent.event_type == "SOURCE_RECHECKED"))
        )


def us_variants(e: Env) -> set[str]:
    with e.db() as s:
        ids = s.scalars(select(m.LabelVariant.id)).all()
    return {v for v in ids if ":US-" in v}


def test_sign_in_required(env: Env) -> None:
    assert env.c.get(BASE).status_code == 401
    assert env.c.post(f"{BASE}/recheck", json={"source": "ecfr-21-801"}).status_code == 401


def test_list_shows_cited_clauses_and_saved_versions(env: Env) -> None:
    env.as_user("auditor")
    r = env.c.get(BASE)
    assert r.status_code == 200, r.text
    body = r.json()
    by_name = {s["source"]: s for s in body["sources"]}
    assert set(by_name) == {
        "ecfr-21-801",
        "ecfr-21-801-18",  # 7 Dec: cited by the proposed US-DATE-FORMAT rule
        "eu-impl-2025-1234",  # 9 Dec: the eIFU amending act (phase 3)
        "eu-mdr-annex-vi-part-c",  # 10 Dec: UDI-DI reassignment, 3.9 (RA review)
        "eu-mdr-2017-745",
        "fda-mr-guidance-2023",
    }
    assert by_name["ecfr-21-801-18"]["cited_clauses"]["801.18"]["proposed_rules"] == [
        "US-DATE-FORMAT@1.0",
        "US-EXPIRY-PRESENCE-POLICY@1.0",  # 10 Dec: the presence policy split from the format rule
    ]
    ecfr = by_name["ecfr-21-801"]
    assert ecfr["integrity_ok"] and ecfr["provenance"] == "PUBLIC_VERIFIED_SOURCE"
    assert ecfr["cited_clauses"]["801.109"]["active_rules"] == ["US-RX-ONLY@1.0"]
    # Oldest first: the live eCFR fetch of 6 Dec (as of 2026-12-03), then the SIMULATED demo edit.
    assert [(v["name"], v["provenance"]) for v in ecfr["versions"]] == [
        ("2026-12-03-FETCHED.json", "PUBLIC_FETCHED"),
        (SIMULATED, "SIMULATED"),
    ]
    assert all(v["integrity_ok"] for v in ecfr["versions"])
    annex = by_name["eu-mdr-2017-745"]["cited_clauses"]["Annex I 23.2"]
    assert annex["active_rules"] == [
        "EU-LOT-NUMBER@1.0",
        "EU-SINGLE-USE@1.0",
        "EU-STERILE-INDICATION@1.0",
    ]
    assert annex["proposed_rules"] == [
        "EU-AUTHORISED-REP@1.0",
        "EU-CUSTOM-MADE@1.0",  # 9 Dec (phase 3): + CUSTOM-MADE, DEVICE-NAME, PACKAGE-CONTENTS
        "EU-DEVICE-NAME@1.0",
        "EU-IMMEDIATE-WARNING@1.0",  # 10 Dec (RA review): + warning, investigational, storage
        "EU-INVESTIGATIONAL-WORDING@1.0",
        "EU-MANUFACTURE-DATE@1.0",  # 10 Dec, second round
        "EU-MD-INDICATION@1.0",
        "EU-MFR-NAME-ADDRESS@1.0",
        "EU-PACKAGE-CONTENTS@1.0",
        "EU-STORAGE-CONDITIONS@1.0",
        "EU-USE-BY-DATE@1.0",
    ]
    mdr_versions = by_name["eu-mdr-2017-745"]["versions"]  # live fetch of 6 Dec
    assert [(v["name"], v["provenance"]) for v in mdr_versions] == [
        ("2026-01-01-FETCHED.json", "PUBLIC_FETCHED")
    ]
    assert by_name["fda-mr-guidance-2023"]["versions"] == []
    assert body["live_fetch"] is False
    assert "not continuous" in body["notice"]


def test_recheck_finds_the_changed_clause_rules_and_labels(env: Env, base_ds: Dataset) -> None:
    with env.db() as session:  # a second product, which is not an Rx device
        add_ruler(session, base_ds)
        session.commit()
    env.as_user("engineer")
    before = (DATA_DIR / "sources" / "ecfr-21-801.json").read_bytes()
    r = env.c.post(f"{BASE}/recheck", json={"source": "ecfr-21-801"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["verdict"] == "REVIEW_REQUIRED"
    assert body["compared"]["name"] == SIMULATED and body["compared"]["provenance"] == "SIMULATED"
    found = {(f["code"], f["clause"]) for f in body["findings"]}
    assert found == {("CITED_CLAUSE_CHANGED", "801.109"), ("SIMULATED_VERSION", None)}
    changed = [c for c in body["changes"] if c["status"] != "UNCHANGED"]
    assert [c["clause"] for c in changed] == ["801.109"]
    assert any(s["op"] == "added" for s in changed[0]["segments"])

    assert body["rules_to_review"] == [
        {"rule": "US-METHOD-OF-USE@1.0", "status": "PROPOSED", "clauses": ["801.109"]},
        {"rule": "US-RX-ONLY@1.0", "status": "ACTIVE", "clauses": ["801.109"]},
    ]
    affected = {a["variant_id"]: a for a in body["affected_labels"]}
    us = us_variants(env)
    rx_family = {v for v in us if v.startswith("CVC-7020")}
    assert rx_family and set(affected) == rx_family  # WR-83 is not an Rx device
    assert any(v.startswith("WR-83") for v in us)
    assert all(a["elements"] == ["RX_STATEMENT"] for a in affected.values())
    assert all(a["rules"] == ["US-RX-ONLY@1.0"] for a in affected.values())
    assert body["labels_affected"] == len(rx_family)
    assert "not law" in body["notice"] or "SIMULATED" in body["notice"]

    # Read-only towards the evidence; one audited event.
    assert (DATA_DIR / "sources" / "ecfr-21-801.json").read_bytes() == before
    (event,) = events(env)
    payload: Any = event.canonical_payload_json
    payload = json.loads(payload) if isinstance(payload, str) else payload
    assert event.actor_id == "engineer" and event.entity_ref == "source-recheck:ECFR-21-801"
    assert payload["verdict"] == "REVIEW_REQUIRED"
    assert payload["compared_provenance"] == "SIMULATED"
    assert payload["changed_clauses"] == ["801.109"]
    assert payload["rules_to_review"] == ["US-METHOD-OF-USE@1.0", "US-RX-ONLY@1.0"]
    assert payload["labels_affected"] == len(rx_family)
    assert payload["cited_sha256"].startswith("sha256:")


def test_recheck_explicit_version_and_bad_requests(env: Env) -> None:
    env.as_user("engineer")
    ok = env.c.post(f"{BASE}/recheck", json={"source": "ecfr-21-801", "version": SIMULATED})
    assert ok.status_code == 200, ok.text
    none_saved = env.c.post(f"{BASE}/recheck", json={"source": "fda-mr-guidance-2023"})
    assert none_saved.status_code == 409
    assert none_saved.json()["error"]["code"] == "NO_SAVED_VERSION"
    assert env.c.post(f"{BASE}/recheck", json={"source": "nope"}).status_code == 404
    missing = env.c.post(f"{BASE}/recheck", json={"source": "ecfr-21-801", "version": "x.json"})
    assert missing.status_code == 404
    for bad in ({"source": "../ecfr-21-801"}, {"source": "ecfr-21-801", "version": "../a.json"}):
        assert env.c.post(f"{BASE}/recheck", json=bad).status_code == 422
    extra = env.c.post(f"{BASE}/recheck", json={"source": "ecfr-21-801", "live": True})
    assert extra.status_code == 422
    assert len(events(env)) == 1  # only the successful re-check is recorded
