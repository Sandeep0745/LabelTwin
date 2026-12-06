"""Regenerate the deck's artwork images OFFLINE with the current renderer (review fix 8).

- assets/redline_demoA.png: Demo A (MR Unsafe -> MR Conditional) drafted for the US unit pouch of
  CVC-7020-15-1L and redlined, on a fresh temporary database (render-0.2.0: distinct symbols).
- assets/redline_bl01.png: copied from the committed BL-01 evidence folder (ADR-023).

The app screenshots (shot_*.png) need the running app and are not touched here.

Usage: uv run python docs/deck/make_assets.py
"""

import shutil
import sys
import tempfile
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import demo_check as dc  # noqa: E402

from labeltwin.rules.loader import load_dataset  # noqa: E402

ASSETS = Path(__file__).resolve().parent / "assets"
BL01 = ROOT / "artifacts" / "ai_runs" / "bl01-demo-20261122-192133" / "7_redline.png"
VID = "CVC-7020-15-1L:unit:US-en"


def main() -> int:
    dc._offline()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        client, engine = dc._app(Path(d), load_dataset())
        try:
            with client as c:
                r = c.post(
                    "/api/v1/auth/login", json={"user_id": "engineer", "password": dc.PASSWORD}
                )
                assert r.status_code == 200, r.text
                sim = c.post(
                    "/api/v1/changes/simulate",
                    json={"change": dc.DEMO_A, "effective_at": "2026-11-25T00:00:00Z"},
                ).json()
                cid = sim["change_id"]
                head = {"Idempotency-Key": uuid.uuid4().hex}
                assert c.post(f"/api/v1/changes/{cid}/commit", headers=head).status_code == 200
                revs = c.post(f"/api/v1/changes/{cid}/draft-labels").json()["revisions"]
                rid = next(x["revision_id"] for x in revs if x["variant_id"] == VID)
                png = c.get(f"/api/v1/labels/{rid}/redline.png").content
        finally:
            engine.dispose()
    (ASSETS / "redline_demoA.png").write_bytes(png)
    shutil.copyfile(BL01, ASSETS / "redline_bl01.png")
    print("wrote assets/redline_demoA.png and assets/redline_bl01.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
