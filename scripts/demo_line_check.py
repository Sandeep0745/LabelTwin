"""Review fix 7 evidence: a SIMULATED line-side check, fully OFFLINE, on a temporary database.

Releases change A (MR Conditional) for every affected label, issues work order WO1 for the US unit
pouch of CVC-7020-15-1L, prints and scans the pack (ACCEPT); releases change B (prescription ->
OTC) for that pouch, issues WO2, scans the new pack (ACCEPT) and the OLD pack (HOLD: superseded
revision, although its GS1 barcode still matches). The RA/QA/operator steps are scripted demo
users, not people. Not line clearance.

Usage: uv run python scripts/demo_line_check.py  ->  artifacts/line_check/line-check-<timestamp>/
"""

import base64
import json
import sys
import tempfile
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import demo_check as dc  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from labeltwin.authoring.render import pdf_to_png  # noqa: E402
from labeltwin.rules.loader import load_dataset  # noqa: E402
from labeltwin_api.config import REPO_ROOT  # noqa: E402

VID = "CVC-7020-15-1L:unit:US-en"
PACK = {"sku": "CVC-7020-15-1L", "pack_level": "unit", "market": "US", "language": "en"}


def _idem() -> dict[str, str]:
    return {"Idempotency-Key": uuid.uuid4().hex}


class Demo:
    def __init__(self, c: TestClient) -> None:
        self.c = c

    def login(self, uid: str) -> None:
        r = self.c.post("/api/v1/auth/login", json={"user_id": uid, "password": dc.PASSWORD})
        assert r.status_code == 200, r.text

    def release_change(self, change: dict[str, Any], on: str, only: str | None) -> dict[str, str]:
        """Draft, verify, sign and release a change. `only` limits it to one label AND the other
        pack levels of the same SKU, market and language, which release with it (ADR-037)."""
        self.login("engineer")
        sim = self.c.post("/api/v1/changes/simulate", json={"change": change, "effective_at": on})
        cid = sim.json()["change_id"]
        assert self.c.post(f"/api/v1/changes/{cid}/commit", headers=_idem()).status_code == 200
        revs = self.c.post(f"/api/v1/changes/{cid}/draft-labels").json()["revisions"]
        out = {r["variant_id"]: r["revision_id"] for r in revs}

        def level_key(vid: str) -> tuple[str, str]:
            sku, _, market = vid.split(":")
            return sku, market

        chosen = [v for v in out if not only or level_key(v) == level_key(only)]
        for vid in chosen:
            rid = out[vid]
            self.login("engineer")
            v = self.c.post(f"/api/v1/labels/{rid}/verify").json()
            for uid in ("ra", "qa"):
                self.login(uid)
                body = {
                    "decision": "APPROVE",
                    "reason": "scripted demo",
                    "password": dc.PASSWORD,
                    "artifact_hash": v["artifact_hash"],
                }
                self.c.post(f"/api/v1/approvals/{rid}/decision", json=body, headers=_idem())
        released: set[str] = set()
        for vid in chosen:
            if out[vid] in released:
                continue  # already released with another pack level (ADR-037 release set)
            r = self.c.post(f"/api/v1/labels/{out[vid]}/release", headers=_idem())
            assert r.status_code == 200, r.text
            released |= {out[vid], *r.json()["released_with"]}
        return out

    def work_order(self, effective: str) -> dict[str, Any]:
        self.login("engineer")
        r = self.c.post(
            "/api/v1/work-orders", json={**PACK, "lot": "DEMO-LOT-001", "effective_date": effective}
        )
        assert r.status_code == 201, r.text
        body: dict[str, Any] = r.json()
        return body

    def print_job(self, wo: str) -> bytes:
        self.login("operator")
        return self.c.get(f"/api/v1/work-orders/{wo}/print-job.pdf").content

    def scan(self, wo: str, pdf: bytes) -> dict[str, Any]:
        self.login("operator")
        r = self.c.post(
            f"/api/v1/work-orders/{wo}/scan",
            json={"file_b64": base64.b64encode(pdf).decode(), "kind": "pdf"},
        )
        assert r.status_code == 200, r.text
        body: dict[str, Any] = r.json()
        return body


def main() -> int:
    dc._offline()
    out = REPO_ROOT / "artifacts" / "line_check" / f"line-check-{datetime.now(UTC):%Y%m%d-%H%M%S}"
    out.mkdir(parents=True)
    ds = load_dataset()
    results: dict[str, Any] = {}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        client, engine = dc._app(Path(d), ds)
        with client as c:
            # demo_check's temp app has engineer/ra/qa; add the line operator.
            from sqlalchemy.orm import sessionmaker

            from labeltwin.domain.enums import Role
            from labeltwin_api.auth import hash_password
            from labeltwin_api.db import models as m

            with sessionmaker(bind=engine)() as s:
                s.add(
                    m.User(
                        id="operator",
                        role=Role.OPERATOR,
                        display_name="Demo operator",
                        password_hash=hash_password(dc.PASSWORD),
                    )
                )
                s.commit()
            demo = Demo(c)
            a = demo.release_change(dc.DEMO_A, "2026-11-20T00:00:00Z", None)
            wo1 = demo.work_order("2026-11-21")
            wo_future = demo.work_order("2026-12-05")  # issued before B is released
            old_pack = demo.print_job(wo1["work_order_id"])
            results["1_current_pack_wo1"] = demo.scan(wo1["work_order_id"], old_pack)
            b = demo.release_change(
                {"type": "facts", "skus": "all", "set": {"rx_device": False}},
                "2026-12-01T00:00:00Z",
                VID,
            )
            wo2 = demo.work_order("2026-12-02")
            new_pack = demo.print_job(wo2["work_order_id"])
            results["2_current_pack_wo2"] = demo.scan(wo2["work_order_id"], new_pack)
            results["3_old_pack_wo2_superseded"] = demo.scan(wo2["work_order_id"], old_pack)
            results["4_old_pack_wo1_still_in_effect_21nov"] = demo.scan(
                wo1["work_order_id"], old_pack
            )
            results["5_old_pack_wo_future_stale_work_order"] = demo.scan(
                wo_future["work_order_id"], old_pack
            )
            demo.login("qa")
            trail = {
                w["work_order_id"]: c.get(f"/api/v1/work-orders/{w['work_order_id']}").json()
                for w in (wo1, wo2, wo_future)
            }
            chain = c.get("/api/v1/audit/verify-chain").json()
        engine.dispose()

    (out / "print_job_old_R1.pdf").write_bytes(old_pack)
    (out / "print_job_old_R1.png").write_bytes(pdf_to_png(old_pack, dpi=150))
    (out / "print_job_new_R2.pdf").write_bytes(new_pack)
    (out / "print_job_new_R2.png").write_bytes(pdf_to_png(new_pack, dpi=150))
    dump = {
        "revisions": {"R1 (change A)": a[VID], "R2 (change B)": b[VID]},
        "work_orders": {"WO1 (21 Nov)": wo1, "WO2 (2 Dec)": wo2, "WO-future (5 Dec)": wo_future},
        "scans": results,
        "audit": trail,
        "audit_chain": chain,
    }
    (out / "results.json").write_text(json.dumps(dump, indent=2) + "\n", "utf-8", newline="\n")
    rows = "\n".join(
        f"| {k[2:]} | {v['outcome']} | {', '.join(r['code'] for r in v['reasons']) or '-'} | "
        f"{(v['decoded']['product'] or {}).get('01')} | "
        f"{(v['decoded']['revision_code'] or {}).get('revision_id')} |"
        for k, v in results.items()
    )
    (out / "README.md").write_text(
        f"""# Line check: SIMULATED line-side scan (review fix 7, ADR-025)

Not line clearance. Written offline by `scripts/demo_line_check.py` on a temporary database; RA, QA
and operator steps are scripted demo users. Pack: `{VID}`. R1 = released under change A (effective
20 Nov); R2 = released under change B (effective 1 Dec), which superseded R1.

| Scan | Outcome | Reasons | GS1 GTIN read | Revision code read |
|---|---|---|---|---|
{rows}

The old pack's GS1 barcode is identical to the new pack's (same GTIN and lot), yet it is held for
WO2: only the revision code in the print-job strip tells the two artworks apart. For WO1 (production
on 21 Nov, before B takes effect) the same old pack is correctly accepted. Every work order and scan
is a hash-chained audit event (`results.json` → `audit`; chain check: {chain.get("ok")}).

Files: `print_job_old_R1.*`, `print_job_new_R2.*` (released artwork unchanged + revision strip),
`results.json` (work orders, every scan, audit events).
""",
        "utf-8",
        newline="\n",
    )
    print(f"Written to {out}")
    for k, v in results.items():
        print(f"{k:45} {v['outcome']:6} {[r['code'] for r in v['reasons']]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
