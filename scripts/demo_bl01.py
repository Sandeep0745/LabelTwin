"""Review fix 3: write the BL-01 evidence folder, "what did AI actually do?", fully OFFLINE.

Drives the real app on a fresh temporary database (your dev database is never touched) through:
source passage -> recorded Gemini response -> gates -> RA decision -> reviewed rule (proposed/) ->
rule_add change -> impact -> commit -> draft -> redline -> verify -> RA + QA signatures -> release.

The RA/QA steps here are SCRIPTED demo users acting out the approved workflow; they are not a
person's review. In a live demo a person clicks Accept in AI Lab and signs in Label Studio.

Usage: uv run python scripts/demo_bl01.py   ->  artifacts/ai_runs/bl01-demo-<timestamp>/
"""

# ruff: noqa: E501  (the README template below is a markdown table)
import json
import shutil
import sys
import tempfile
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import demo_check as dc  # noqa: E402  (reuses its offline guard and temp-app builder)

from labeltwin.ai.corpus import load_corpus  # noqa: E402
from labeltwin.domain.hashing import sha256_hex  # noqa: E402
from labeltwin.rules.loader import DATA_DIR, PROPOSED_DIR, load_dataset  # noqa: E402
from labeltwin.rules.schema import Rule  # noqa: E402
from labeltwin_api.ai_recorded import RECORDED  # noqa: E402
from labeltwin_api.config import REPO_ROOT  # noqa: E402

RULE_FILE = "eu-mfr-name-address.yaml"
VARIANT = "CVC-7020-15-3L:unit:EU-de"


def _dump(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", "utf-8", newline="\n")


def main() -> int:
    dc._offline()
    out = REPO_ROOT / "artifacts" / "ai_runs" / f"bl01-demo-{datetime.now(UTC):%Y%m%d-%H%M%S}"
    out.mkdir(parents=True)
    rec = RECORDED["BL-01"]
    rule_path = DATA_DIR / PROPOSED_DIR / RULE_FILE
    rule = Rule.model_validate(yaml.safe_load(rule_path.read_text("utf-8")))
    change = {"type": "rule_add", "rule_file": RULE_FILE, "content_hash": rule.content_hash}
    ds = load_dataset()

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        client, engine = dc._app(Path(d), ds)
        try:
            with client as c:

                def login(uid: str) -> None:
                    r = c.post("/api/v1/auth/login", json={"user_id": uid, "password": dc.PASSWORD})
                    assert r.status_code == 200, r.text

                def idem() -> dict[str, str]:
                    return {"Idempotency-Key": uuid.uuid4().hex}

                login("engineer")
                cand = c.post("/api/v1/ai/candidates", json={"task_id": "BL-01"}).json()
                assert cand["decision"] == "NEEDS_REVIEW", cand
                span = cand["candidate"]["retrieved_spans"][0]
                doc = load_corpus()[span["document_id"]]
                (out / "1_source_passage.txt").write_text(
                    f"{doc.title}\ndocument {doc.id}, sha256 {doc.sha256}, "
                    f"characters [{span['start']}:{span['end']}]\n\n"
                    f"{doc.text[span['start'] : span['end']]}\n",
                    "utf-8",
                    newline="\n",
                )
                shutil.copyfile(REPO_ROOT / rec.raw_file, out / "2_model_response.txt")
                _dump(
                    out / "3_gates.json",
                    {
                        k: cand[k]
                        for k in (
                            "provider_label",
                            "provider",
                            "prompt_version",
                            "prompt_hash",
                            "decision",
                            "stage",
                            "reasons",
                            "gates",
                            "lab",
                            "diff",
                        )
                    },
                )

                login("ra")
                note = (
                    "23.2(c) supports it; finish as a rule with the existing manufacturer elements"
                )
                review = c.post(
                    f"/api/v1/ai/candidates/{cand['candidate_row_id']}/review",
                    json={"decision": "ACCEPT_FOR_DEMO", "note": note},
                ).json()
                _dump(
                    out / "4_reviewer_decision.json",
                    {
                        "who": "SCRIPTED demo user 'ra' (not a person's review)",
                        **review["review"],
                        "draft_rule_yaml": review["draft_rule_yaml"],
                    },
                )
                shutil.copyfile(rule_path, out / "5_reviewed_rule.yaml")

                login("engineer")
                sim = c.post(
                    "/api/v1/changes/simulate",
                    json={
                        "change": change,
                        "effective_at": "2026-11-20T00:00:00Z",
                    },
                ).json()
                _dump(
                    out / "6_impact.json",
                    {
                        "change": change,
                        "affected_variants": len(sim["affected"]),
                        "created": sorted({k for v in sim["affected"] for k in v["created"]}),
                        "markets": sorted({v["market"] for v in sim["affected"]}),
                        "why": next(
                            v["why"] for v in sim["affected"] if v["variant_id"] == VARIANT
                        ),
                        "where_used_cannot_find": len(
                            sim["where_used_baseline"]["new_elements_not_findable"]
                        ),
                    },
                )
                cid = sim["change_id"]
                assert c.post(f"/api/v1/changes/{cid}/commit", headers=idem()).status_code == 200
                revs = c.post(f"/api/v1/changes/{cid}/draft-labels").json()["revisions"]
                rid = next(r["revision_id"] for r in revs if r["variant_id"] == VARIANT)
                _dump(out / "7_redline.json", c.get(f"/api/v1/labels/{rid}/redline").json())
                (out / "7_redline.png").write_bytes(
                    c.get(f"/api/v1/labels/{rid}/redline.png").content
                )
                (out / "8_artwork_after.png").write_bytes(
                    c.get(f"/api/v1/labels/{rid}/artwork", params={"format": "png"}).content
                )
                v = c.post(f"/api/v1/labels/{rid}/verify").json()
                # ADR-037: the shelf box of the same SKU and language releases with the pouch.
                shelf_vid = VARIANT.replace(":unit:", ":shelf:")
                shelf = next(r["revision_id"] for r in revs if r["variant_id"] == shelf_vid)
                shelf_hash = c.post(f"/api/v1/labels/{shelf}/verify").json()["artifact_hash"]

                def approve(uid):
                    login(uid)
                    out = {}
                    for target, digest in ((rid, v["artifact_hash"]), (shelf, shelf_hash)):
                        out[target] = c.post(
                            f"/api/v1/approvals/{target}/decision",
                            headers=idem(),
                            json={
                                "decision": "APPROVE",
                                "reason": "scripted demo",
                                "password": dc.PASSWORD,
                                "artifact_hash": digest,
                            },
                        ).json()
                    return out[rid]

                ra = approve("ra")
                qa = approve("qa")
                rel = c.post(f"/api/v1/labels/{rid}/release", headers=idem()).json()
                trace = c.get(f"/api/v1/labels/{rid}/trace/MANUFACTURER_NAME").json()
                _dump(
                    out / "9_release_and_trace.json",
                    {
                        "verify": {k: v[k] for k in ("verdict", "artifact_hash", "status")},
                        "signatures": [ra.get("status"), qa.get("status")],
                        "release": rel,
                        "trace": trace,
                    },
                )
        finally:
            engine.dispose()

    red = json.loads((out / "7_redline.json").read_text("utf-8"))
    (out / "README.md").write_text(
        f"""# BL-01: what did AI actually do? (review fix 3, ADR-023)

Written offline by `scripts/demo_bl01.py` on a temporary database. The model response is a
**RECORDED LIVE OUTPUT** from the POST-HOC run `{rec.run}` (sha256 {rec.raw_sha256}); it was
replayed, not requested again. The RA and QA steps were **scripted demo users**, not a person.

| Step | File | What it shows |
|---|---|---|
| Source | `1_source_passage.txt` | MDR Annex I 23.2(c), exact characters the model quoted |
| Model | `2_model_response.txt` | Gemini's JSON: ADD manufacturer name and address for EU labels |
| Gates | `3_gates.json` | schema, evidence, DSL, scope, facts and counterexample checks: {cand["decision"]} |
| Reviewer | `4_reviewer_decision.json` | RA accepted; still only an incomplete draft, nothing active |
| Rule review | `5_reviewed_rule.yaml` | edits with reasons; content {rule.content_hash}; ai_provisional (H-7) |
| Impact | `6_impact.json` | rule_add change: {len(sim["affected"])} EU labels gain MANUFACTURER_NAME and MANUFACTURER_ADDRESS |
| Artwork | `7_redline.json`, `7_redline.png`, `8_artwork_after.png` | {VARIANT}: added {", ".join(red["added"])} |
| Release | `9_release_and_trace.json` | verified, RA + QA signed, released; trace back to the source |

Limits: one case; the cases were written by the system's author (H-6); the rule review is AI
provisional (H-7); the run that produced the response was POST-HOC (prompt changed after seeing
the pre-registered run's outputs, benchmark.md §12.1).
""",
        "utf-8",
        newline="\n",
    )
    print(f"Written to {out}")
    print(
        f"raw response sha256 check: {sha256_hex((out / '2_model_response.txt').read_bytes()) == rec.raw_sha256}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
