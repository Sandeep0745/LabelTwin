"""Review fix 3, BL-01 end to end (ADR-023): a real model proposal changes the artwork, but only
through a reviewer's decision, a reviewed rule and the normal governed change.

source passage -> recorded Gemini response -> gates -> RA review -> reviewed rule file ->
rule_add change -> impact on 24 EU labels -> commit -> draft -> redline -> verify -> sign ->
release.
"""

import socket
from pathlib import Path
from typing import Any

import pytest
import yaml

from labeltwin.compiler.model import RuleSet
from labeltwin.rules.loader import DATA_DIR, load_dataset
from labeltwin.rules.schema import Rule
from labeltwin_api.ai_recorded import RECORDED, RecordedProvider, RecordingUnavailable
from tests.conftest import idem
from tests.integration.conftest import Env
from tests.integration.test_governance_api import approve_siblings, release, sign

RULE_FILE = "eu-mfr-name-address.yaml"
EU_UNIT_DE = "CVC-7020-15-3L:unit:EU-de"


def reviewed_rule() -> Rule:
    raw = yaml.safe_load((DATA_DIR / "curated_rules/proposed" / RULE_FILE).read_text("utf-8"))
    return Rule.model_validate(raw)


def rule_add() -> dict[str, Any]:
    return {
        "type": "rule_add",
        "rule_file": RULE_FILE,
        "content_hash": reviewed_rule().content_hash,
    }


@pytest.fixture
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_a: Any, **_k: Any) -> None:
        raise AssertionError("network access attempted")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


def test_bl01_from_model_response_to_released_artwork(env: Env, no_network: None) -> None:
    active_before = RuleSet.active(load_dataset().rules).hash

    # 1. AI Lab replays the committed Gemini response (labelled RECORDED, no new call).
    env.as_user("engineer")
    r = env.c.post("/api/v1/ai/candidates", json={"task_id": "BL-01"})
    assert r.status_code == 201, r.text
    cand = r.json()
    assert cand["provider"] == {"kind": "RECORDED", "name": "gemini", "model": "gemini-2.5-flash"}
    assert cand["provider_label"].startswith("RECORDED LIVE OUTPUT")
    assert cand["decision"] == "NEEDS_REVIEW", cand["reasons"]
    span = cand["candidate"]["retrieved_spans"][0]
    assert span["quoted_text"].startswith("(c) the name, registered trade name")

    # 2. A qualified reviewer (RA) accepts it: still only an incomplete draft, nothing active.
    env.as_user("ra")
    rid = cand["candidate_row_id"]
    note = "23.2(c) supports it; finish as a rule with the existing manufacturer elements"
    r = env.c.post(
        f"/api/v1/ai/candidates/{rid}/review", json={"decision": "ACCEPT_FOR_DEMO", "note": note}
    )
    assert r.status_code == 200 and "INCOMPLETE DRAFT" in r.json()["draft_rule_yaml"]
    assert RuleSet.active(load_dataset().rules).hash == active_before

    # 3. The reviewed rule (proposed/, not active) enters through a governed change.
    env.as_user("engineer")
    sim = env.c.post(
        "/api/v1/changes/simulate",
        json={"change": rule_add(), "effective_at": "2026-11-20T00:00:00Z"},
    )
    assert sim.status_code == 201, sim.text
    body = sim.json()
    affected = {v["variant_id"]: v for v in body["affected"]}
    assert len(affected) == 24 and all(":EU-" in v for v in affected)
    assert all(
        set(v["created"]) == {"MANUFACTURER_NAME", "MANUFACTURER_ADDRESS"}
        for v in affected.values()
    )
    why = affected[EU_UNIT_DE]["why"][0]
    assert why["rules"] == ["EU-MFR-NAME-ADDRESS@1.0"]
    assert "23.2(c)" in why["citations"][0]
    # where-used (B2) cannot name elements that exist on no label
    assert set(body["where_used_baseline"]["new_elements_not_findable"]) == set(affected)

    cid = body["change_id"]
    assert env.c.post(f"/api/v1/changes/{cid}/commit", headers=idem()).status_code == 200
    revs = env.c.post(f"/api/v1/changes/{cid}/draft-labels").json()["revisions"]
    rev = next(x["revision_id"] for x in revs if x["variant_id"] == EU_UNIT_DE)

    # 4. The artwork change: the redline shows the two added elements.
    red = env.c.get(f"/api/v1/labels/{rev}/redline").json()
    assert red["against"].endswith("@C")
    assert {"MANUFACTURER_NAME", "MANUFACTURER_ADDRESS"} <= set(red["added"])
    assert red["removed"] == [] and red["changed"] == []
    assert env.c.get(f"/api/v1/labels/{rev}/redline.png").headers["content-type"] == "image/png"

    # 5. Normal verification, two signatures and release; the trace reaches the source.
    v = env.c.post(f"/api/v1/labels/{rev}/verify").json()
    assert v["status"] == "PENDING_RA", v
    assert sign(env, "ra", rev, v["artifact_hash"]).json()["status"] == "PENDING_QA"
    assert sign(env, "qa", rev, v["artifact_hash"]).json()["status"] == "APPROVED"
    approve_siblings(env, cid, rev)  # ADR-037: the EU German shelf box releases with the pouch
    assert release(env, rev).status_code == 200
    t = env.c.get(f"/api/v1/labels/{rev}/trace/MANUFACTURER_NAME").json()
    assert t["missing_links"] == [], t["missing_links"]
    assert t["rules"][0]["rule"] == "EU-MFR-NAME-ADDRESS@1.0"

    # The rules folder was never touched.
    assert RuleSet.active(load_dataset().rules).hash == active_before


def test_rule_add_refuses_a_changed_or_unreviewed_rule(env: Env) -> None:
    env.as_user("engineer")
    bad_hash = {**rule_add(), "content_hash": "sha256:" + "0" * 64}
    r = env.c.post("/api/v1/changes/simulate", json={"change": bad_hash})
    assert r.status_code == 422 and "changed since it was reviewed" in r.text
    missing = {**rule_add(), "rule_file": "no-such-rule.yaml"}
    assert env.c.post("/api/v1/changes/simulate", json={"change": missing}).status_code == 422
    escape = {**rule_add(), "rule_file": "../rules/us-rx-only.yaml"}
    assert env.c.post("/api/v1/changes/simulate", json={"change": escape}).status_code == 422


def test_unreviewed_proposed_rule_is_refused(tmp_path: Path) -> None:
    from labeltwin.rules.loader import DatasetError, load_proposed_rule

    raw = yaml.safe_load((DATA_DIR / "curated_rules/proposed" / RULE_FILE).read_text("utf-8"))
    raw["review"] = {"activated": False}
    (tmp_path / "curated_rules/proposed").mkdir(parents=True)
    (tmp_path / "curated_rules/proposed" / RULE_FILE).write_text(yaml.safe_dump(raw), "utf-8")
    with pytest.raises(DatasetError, match="rule review not complete"):
        load_proposed_rule(RULE_FILE, tmp_path)


def test_recorded_replay_refuses_a_different_prompt() -> None:
    with pytest.raises(RecordingUnavailable, match="prompt differs"):
        RecordedProvider().propose("BL-01", "a different prompt")
    assert set(RECORDED) == {"BL-01"}
