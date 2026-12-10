"""One change, one lineage: EO -> radiation sterilisation, from impact to released artwork.

Deck audit (10 Dec 2026): slide 4 used to mix screens from two changes. This test runs ONE change
through the real API on a fresh database and asserts every step, and with LABELTWIN_E2E_RECORD=1
it writes the IDs, hashes, timestamps and outcomes to artifacts/e2e/<time>/record.json so the deck
quotes one consistent run. Sign-offs are made by the test accounts, not by a person reviewing the
label. In the same run:

  * a stale signature (wrong artifact hash) is refused;
  * the RA account cannot sign the QA step;
  * a sandbox copy that differs ONLY by a corrupted barcode check digit gets exactly one blocking
    verification finding (UDI_INVALID) while the released original has none;
  * the audit chain verifies.

The change starts as a plain-language sentence read by the saved Gemini answer (RECORDED, no
network). The radiation wording did not exist, so the commit is refused until the wording is drafted
(saved answers) and an RA approves it in each language: that refusal is recorded too.
"""

import json
import os
from datetime import UTC, datetime
from typing import Any

from labeltwin_api.config import REPO_ROOT
from tests.integration.conftest import Env
from tests.integration.test_change_prompts_api import (
    RADIATION,
    approve_recorded_wording,
    ask,
    simulate,
)
from tests.integration.test_governance_api import approve_siblings, idem, release, sign

VARIANT = "CVC-7020-20-3L:unit:EU-de"
CHANGE = {"type": "facts", "skus": "all", "set": {"sterilization_method": "RADIATION"}}


def test_radiation_change_one_lineage(env: Env) -> None:
    env.as_user("engineer")
    # 1. Plain-language request -> proposal (saved model answer); a person simulates
    p = ask(env, RADIATION)
    assert p["change"] == {**CHANGE, "skus": p["change"]["skus"]}, p["change"]
    rec: dict[str, Any] = {"sentence": RADIATION, "proposal": p["change"], "variant": VARIANT}
    first = simulate(env, p).json()
    refused = env.c.post(f"/api/v1/changes/{first['change_id']}/commit", headers=idem())
    assert refused.json()["error"]["code"] == "WORDING_MISSING"
    rec["wording_gate"] = {
        "first_commit": refused.json()["error"]["code"],
        "missing": [w["language"] for w in first["missing_wording"]],
    }
    for lang in ("en", "de", "fr"):
        approve_recorded_wording(env, "STERILE_R", lang)

    # 2-8. Impact: labels, element, UDI-DI and IFU, before anything is committed
    sim = simulate(env, p)
    assert sim.status_code == 201, sim.text
    body = sim.json()
    affected = {v["variant_id"]: v for v in body["affected"]}
    assert len(affected) == 24 and all(":EU-" in v for v in affected)
    why = affected[VARIANT]["why"][0]
    udi = body.get("udi_di_impact", [])
    assert udi and {u["status"] for u in udi} == {"REVIEW_REQUIRED"}
    assert all(u["gtin_after"] == u["gtin_before"] for u in udi)  # no identifier invented
    rec["impact"] = {
        "change_id": body["change_id"],
        "affected_labels": len(affected),
        "us_labels_affected": sum(":US-" in v for v in affected),
        "variant_changes": {k: affected[VARIANT].get(k) for k in ("created", "changed", "removed")},
        "rules": why["rules"],
        "citations": why["citations"],
        "udi_di": {"status": "REVIEW_REQUIRED", "packs": len(udi)},
        "ifu_impact": body.get("ifu_impact", []),
    }

    # 9-10. Commit, draft revised artwork, redline against approved revision C
    cid = body["change_id"]
    com = env.c.post(f"/api/v1/changes/{cid}/commit", headers=idem())
    assert com.status_code == 200, com.text
    revs = env.c.post(f"/api/v1/changes/{cid}/draft-labels").json()["revisions"]
    rid = next(x["revision_id"] for x in revs if x["variant_id"] == VARIANT)
    red = env.c.get(f"/api/v1/labels/{rid}/redline").json()
    assert red["against"].endswith("@C")
    rec["redline"] = {k: red[k] for k in ("against", "added", "removed", "changed")}

    # 11. Deterministic verification
    v = env.c.post(f"/api/v1/labels/{rid}/verify").json()
    assert v["status"] == "PENDING_RA", v
    art = v["artifact_hash"]
    rec["verification"] = {"revision_id": rid, "verdict": v["verdict"], "artifact_hash": art}

    # governance probes: a stale hash and the wrong role are refused, nothing changes
    stale = sign(env, "ra", rid, "sha256:" + "0" * 64)
    wrong_role = sign(env, "ra", rid, art)  # RA signs first: allowed
    assert wrong_role.json()["status"] == "PENDING_QA"
    ra_as_qa = sign(env, "ra", rid, art)  # the same RA account tries to sign the QA step
    assert stale.status_code >= 400 and ra_as_qa.status_code >= 400
    rec["refused"] = {
        "stale_artifact_hash": [stale.status_code, stale.json()["error"]["code"]],
        "ra_account_signs_qa_step": [ra_as_qa.status_code, ra_as_qa.json()["error"]["code"]],
    }

    # 12-15. QA signs the same file hash, siblings are approved, the gate releases
    assert sign(env, "qa", rid, art).json()["status"] == "APPROVED"
    approve_siblings(env, cid, rid)
    r = release(env, rid)
    assert r.status_code == 200, r.text
    env.as_user("qa")
    approvals = env.c.get(f"/api/v1/approvals/{rid}").json()
    assert {a["role"] for a in approvals} >= {"RA", "QA"}
    assert len({a["actor_id"] for a in approvals if a["role"] in ("RA", "QA")}) == 2, approvals[
        0
    ].keys()
    trace = env.c.get(f"/api/v1/labels/{rid}/trace/STERILE_INDICATION").json()
    assert trace["missing_links"] == [], trace["missing_links"]
    events = env.c.get(f"/api/v1/audit/{rid}").json()["events"]
    chain = env.c.get("/api/v1/audit/verify-chain").json()
    rec["release"] = {
        "status": r.json().get("status"),
        "change_order": r.json().get("change_order_id") or f"eco-{cid.removeprefix('chg-')}",
        "approvals": approvals,
        "audit_events": [e["event_type"] for e in events],
        "audit_chain": chain,
        "trace_rule": trace["rules"][0]["rule"],
    }

    # Controlled barcode experiment on the released revision: one fault, nothing else changed
    env.as_user("engineer")
    clean = env.c.get(f"/api/v1/labels/{rid}/findings").json()
    inj = env.c.post("/api/v1/sandbox/inject", json={"revision_id": rid, "fault": "CORRUPT_GTIN"})
    assert inj.status_code == 201, inj.text
    blocking = [f["check_id"] for f in inj.json()["blocking"]]
    clean_blocking = [f for f in _items(clean) if f.get("severity") == "blocking"]
    assert clean_blocking == [] and blocking == ["UDI_INVALID"], blocking
    with env.db() as s:
        from labeltwin_api.db import models as m

        assert s.get(m.LabelRevision, rid).status == "RELEASED"  # the original is untouched
    rec["barcode_experiment"] = {
        "A_released_original_blocking_findings": 0,
        "B_sandbox_corrupt_check_digit_blocking_findings": blocking,
        "B_gate_reasons": sorted(x["code"] for x in inj.json()["gate"]["reasons"]),
        "C_original_after_experiment": "RELEASED",
    }

    if os.environ.get("LABELTWIN_E2E_RECORD") == "1":
        out = REPO_ROOT / "artifacts" / "e2e" / datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
        out.mkdir(parents=True, exist_ok=True)
        rec["run_at_utc"] = datetime.now(UTC).isoformat(timespec="seconds")
        rec["note"] = "Test database and test accounts; sign-offs are not a human review."
        env.as_user("engineer")
        (out / "after_artwork.pdf").write_bytes(
            env.c.get(f"/api/v1/labels/{rid}/artwork?format=pdf").content
        )
        (out / "redline.png").write_bytes(env.c.get(f"/api/v1/labels/{rid}/redline.png").content)
        # printable test labels for the physical kit: the released label and sandbox faults
        kit = out / "physical_kit"
        kit.mkdir()
        (kit / "A_correct.pdf").write_bytes(
            env.c.get(f"/api/v1/labels/{rid}/artwork?format=pdf").content
        )
        sid = inj.json()["sandbox_revision_id"]
        (kit / "B_invalid_barcode.pdf").write_bytes(
            env.c.get(f"/api/v1/labels/{sid}/artwork?format=pdf").content
        )
        for name, fault, value in (
            ("C_missing_text", "REMOVE_PHRASE", None),
            ("D_wrong_symbol", "WRONG_SYMBOL_IMAGE", "MR_UNSAFE"),
        ):
            r2 = env.c.post(
                "/api/v1/sandbox/inject",
                json={"revision_id": rid, "fault": fault, "value": value},
            )
            if r2.status_code == 201:
                sid2 = r2.json()["sandbox_revision_id"]
                (kit / f"{name}.pdf").write_bytes(
                    env.c.get(f"/api/v1/labels/{sid2}/artwork?format=pdf").content
                )
                rec.setdefault("physical_kit", {})[name] = [
                    f["check_id"] for f in r2.json()["blocking"]
                ]
        (out / "record.json").write_text(json.dumps(rec, indent=2, default=str), "utf-8")


def _items(findings: Any) -> list[dict[str, Any]]:
    if isinstance(findings, dict):
        return list(findings.get("findings", findings.get("items", [])))
    return list(findings)
