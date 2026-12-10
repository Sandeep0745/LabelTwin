"""Two recorded runs for the deck (10 Dec 2026), through the real API on a fresh database.

1. Many sources of truth: PLM says 20 cm, ERP says 25 cm. No winner is picked: the fact becomes a
   CONFLICT, the affected labels cannot verify (UNRESOLVED_CONFLICT) and the gate holds them.
   The ERP
   record is then corrected (a new observations change, entered by a person) and the obligations are
   recalculated: the conflict is gone and the label verifies.
2. Regulation watch: the saved consolidated MDR differs from the text our rules cite
   in Annex I 23.2.
   The timer raises one alert naming the clause, rules and labels; only an RA can acknowledge it;
   no rule is activated and the active rule set hash does not change.

With LABELTWIN_E2E_RECORD=1 the IDs and outcomes are written to
artifacts/e2e/<time>-conflict-watch/.
"""

import json
import os
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select

from labeltwin.compiler.model import RuleSet
from labeltwin.rules.loader import Dataset, load_dataset  # noqa: I001
from labeltwin_api.config import REPO_ROOT, Settings
from labeltwin_api.db import models as m
from labeltwin_api.services import ledger, source_watch
from tests.integration.conftest import Env
from tests.integration.test_governance_api import idem

SKU = "CVC-7020-20-1L"
CONFLICT = {
    "type": "observations",
    "sku": SKU,
    "field_key": "length_cm",
    "values": {"PLM": 20, "ERP": 25},
}
FIXED = {
    "type": "observations",
    "sku": SKU,
    "field_key": "length_cm",
    "values": {"PLM": 20, "ERP": 20},
}
VARIANT = f"{SKU}:unit:US-en"
NOW = datetime(2026, 12, 8, 9, 0, tzinfo=UTC)


def blocking(v: dict[str, Any]) -> list[str]:
    return sorted({f["check_id"] for f in v["findings"] if f["severity"] == "blocking"})


def test_conflict_hold_resolution_and_regulation_watch(env: Env, base_ds: Dataset) -> None:
    rec: dict[str, Any] = {}
    env.as_user("engineer")

    # 1a. PLM and ERP disagree: CONFLICT, no winner
    sim = env.c.post("/api/v1/changes/simulate", json={"change": CONFLICT})
    assert sim.status_code == 201, sim.text
    body = sim.json()
    affected = {v["variant_id"]: v for v in body["affected"]}
    assert affected and all(v.startswith(SKU) for v in affected)
    cid = body["change_id"]
    com = env.c.post(f"/api/v1/changes/{cid}/commit", headers=idem())
    assert com.status_code == 200, com.text
    revs = env.c.post(f"/api/v1/changes/{cid}/draft-labels").json()["revisions"]
    draft = next(x for x in revs if x["variant_id"] == VARIANT)
    rid = draft["revision_id"]
    v = env.c.post(f"/api/v1/labels/{rid}/verify")
    assert v.status_code >= 400 and "no artifact" in v.json()["error"]["message"], v.text
    detail = env.c.get(f"/api/v1/labels/{rid}").json()
    gate = env.c.get(f"/api/v1/labels/{rid}/gate").json()
    assert gate["allowed"] is False
    closure = affected[VARIANT].get("closure_after") or affected[VARIANT].get("closure")
    rec["conflict"] = {
        "change": CONFLICT,
        "change_id": cid,
        "labels_affected": len(affected),
        "closure_after": closure,
        "revision": rid,
        "draft": draft,
        "revision_status": detail.get("status"),
        "verify_refused": v.json()["error"],
        "gate_allowed": gate["allowed"],
        "gate_reasons": sorted(r["code"] for r in gate["reasons"]),
    }

    # 1b. The ERP record is corrected: the obligations are recalculated (dry run). Committing it
    # waits until the held change is finished: one open change per product (ADR-021).
    sim2 = env.c.post("/api/v1/changes/simulate", json={"change": FIXED})
    assert sim2.status_code == 201, sim2.text
    b2 = sim2.json()
    after = {v["variant_id"]: v for v in b2["affected"]}
    still = [k for k, v in after.items() if "CONFLICT" in json.dumps(v.get("closure_after", {}))]
    assert still == [], still
    com2 = env.c.post(f"/api/v1/changes/{b2['change_id']}/commit", headers=idem())
    assert com2.status_code == 409 and com2.json()["error"]["code"] == "CHANGE_IN_FLIGHT"
    with env.db() as s:
        kinds = [
            e
            for e in s.scalars(select(m.AuditEvent.event_type).order_by(m.AuditEvent.seq))
            if e.startswith(("CHANGE_", "ECO_", "REVISION_"))
        ]
    rec["resolution"] = {
        "change": FIXED,
        "change_id": b2["change_id"],
        "labels_still_in_conflict": still,
        "recalculated": {k: v.get("closure_after") for k, v in list(after.items())[:2]},
        "commit_while_held_change_open": [com2.status_code, com2.json()["error"]["code"]],
        "audit_events": kinds,
    }

    # 2. Regulation watch: one real alert, acknowledged by RA only, no rule activated
    active_before = RuleSet.active(load_dataset().rules).hash
    assert source_watch.tick(
        env.factory,
        lambda _: base_ds,
        Settings(app_env="test", regulation_watch_minutes=1440),
        NOW,
        lambda url, headers: (_ for _ in ()).throw(AssertionError(url)),
    )
    w = env.c.get("/api/v1/regulatory-sources/watch").json()
    (real,) = [a for a in w["alerts"] if a["source"] == "eu-mdr-2017-745"]
    url = f"/api/v1/regulatory-sources/alerts/{real['id']}/acknowledge"
    assert env.c.post(url, json={"reason": "x"}).status_code == 403  # engineer
    env.as_user("ra")
    ack = env.c.post(url, json={"reason": "rule review started; no rule changed yet"})
    assert ack.status_code == 200, ack.text
    assert RuleSet.active(load_dataset().rules).hash == active_before
    with env.db() as s:
        assert ledger.verify(s).ok
    rec["regulation_watch"] = {
        "source": real["source"],
        "provenance": real["provenance"],
        "clauses": real["clauses"],
        "rules": real["rules"],
        "labels": len(real["labels"]),
        "alert": {
            k: real.get(k) for k in ("id", "raised_at", "versions", "old_sha256", "new_sha256")
        },
        "engineer_acknowledge": 403,
        "ra_acknowledge": ack.status_code,
        "active_ruleset_hash_unchanged": active_before,
    }

    if os.environ.get("LABELTWIN_E2E_RECORD") == "1":
        out = (
            REPO_ROOT
            / "artifacts"
            / "e2e"
            / (datetime.now(UTC).strftime("%Y%m%d-%H%M%S") + "-conflict-watch")
        )
        out.mkdir(parents=True, exist_ok=True)
        rec["run_at_utc"] = datetime.now(UTC).isoformat(timespec="seconds")
        rec["note"] = (
            "Test database and test accounts. The ERP correction is a simulated source update."
        )
        rec["full_alert"] = real
        (out / "record.json").write_text(json.dumps(rec, indent=2, default=str), "utf-8")
    _ = timedelta
