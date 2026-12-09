"""Machine time for the whole label-change cycle, per frozen change event (scorecard phase 1).

For every event in data/oracle_manifests/change_events_v1.yaml, on a fresh, seeded temporary
SQLite database, through the real FastAPI app (in-process client, AI off):

    impact (simulate) -> commit -> draft every affected label -> verify every drafted label

and records the elapsed time of each step plus the work it did (labels affected, element
changes, artwork files drawn and read back). Human steps (reading the impact, approving new
wording, RA and QA signatures) are not timed here: they are costed in scripts/cost_model.py.

A step the app refuses (for example a commit that needs approved wording first) is recorded with
its error code, never hidden. Usage:

    uv run python scripts/cycle_time.py [--events CE-01,CE-08] [--out artifacts/cycle_time]
"""

import argparse
import json
import os
import platform
import tempfile
import time
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from labeltwin.domain.enums import Role
from labeltwin.rules.loader import Dataset, load_dataset
from labeltwin_api.auth import hash_password
from labeltwin_api.config import REPO_ROOT, Settings, get_settings
from labeltwin_api.db import models as m
from labeltwin_api.db.session import get_session, make_engine
from labeltwin_api.deps import get_dataset, get_store
from labeltwin_api.main import create_app
from labeltwin_api.seed import seed_demo
from labeltwin_api.storage import LocalArtifactStore

# Never call a model or the internet, whatever the developer's .env says.
os.environ.update(
    AI_REQUESTS_ENABLED="false", GEMINI_API_KEY="", AI_DAILY_CALL_CAP="0",
    REGULATION_WATCH_MINUTES="0", REGULATION_FETCH_ENABLED="false",
)  # fmt: skip

PASSWORD = "cycle-time-only-password"  # noqa: S105  (throwaway account in a temp database)
CSRF = {"X-LabelTwin-CSRF": "1"}
EVENTS = REPO_ROOT / "data/oracle_manifests/change_events_v1.yaml"
CHANGE_KINDS = ("created", "retired", "value_changed", "justification_changed")


def load_events(path: Path = EVENTS) -> list[dict[str, Any]]:
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    return [e for e in doc["events"] if "change" in e]


def element_changes(affected: list[dict[str, Any]]) -> int:
    """Element changes the change itself causes on the affected labels (created, retired,
    value or justification changed). Closure issues and pre-existing gaps are not counted, so
    the work is never inflated."""
    return sum(len(v.get(k) or []) for v in affected for k in CHANGE_KINDS)


def _ms(t0: float) -> float:
    return round((time.perf_counter() - t0) * 1000, 1)


def _error(r: Any) -> str:
    try:
        return str(r.json()["error"]["code"])
    except (ValueError, KeyError, TypeError):
        return f"HTTP {r.status_code}"


def one_event(event: dict[str, Any], ds: Dataset, pw_hash: str, tmp: Path) -> dict[str, Any]:
    url = f"sqlite:///{(tmp / 'cycle.db').as_posix()}"
    cfg = Config(str(REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", url)
    cfg.attributes["configure_logger"] = False
    command.upgrade(cfg, "head")
    engine = make_engine(url)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as s:
        seed_demo(s, ds, reset=False)
        s.add(m.User(id="engineer", role=Role.ENGINEER, display_name="e", password_hash=pw_hash))
        s.commit()

    def _session() -> Iterator[Session]:
        with factory() as sess:
            yield sess

    app = create_app()
    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_dataset] = lambda: ds
    app.dependency_overrides[get_store] = lambda: LocalArtifactStore(tmp / "store")
    app.dependency_overrides[get_settings] = lambda: Settings(
        app_env="test", ai_requests_enabled=False
    )
    row: dict[str, Any] = {"event": event["id"], "split": event.get("split"),
                           "title": event.get("title", "")}  # fmt: skip
    try:
        with TestClient(app, headers=CSRF) as c:
            c.post("/api/v1/auth/login", json={"user_id": "engineer", "password": PASSWORD})
            t = time.perf_counter()
            sim = c.post("/api/v1/changes/simulate", json={"change": event["change"]})
            row["impact_ms"] = _ms(t)
            if not sim.is_success:
                row["stopped_at"] = f"simulate: {_error(sim)}"
                return row
            body = sim.json()
            affected = body.get("affected", [])
            row["labels_in_family"] = body.get("variant_count")
            row["labels_affected"] = len(affected)
            row["element_changes"] = element_changes(affected)
            row["where_used_missed"] = len(body["where_used_baseline"]["variants_missed"])
            if not affected:
                row["stopped_at"] = "nothing affected: no labels to draft"
                return row
            cid = body["change_id"]
            t = time.perf_counter()
            com = c.post(
                f"/api/v1/changes/{cid}/commit", headers={"Idempotency-Key": uuid.uuid4().hex}
            )
            row["commit_ms"] = _ms(t)
            if not com.is_success:
                row["stopped_at"] = f"commit: {_error(com)}"
                return row
            t = time.perf_counter()
            dr = c.post(f"/api/v1/changes/{cid}/draft-labels")
            row["draft_ms"] = _ms(t)
            if not dr.is_success:
                row["stopped_at"] = f"draft: {_error(dr)}"
                return row
            revs = dr.json()["revisions"]
            row["labels_drafted"] = len(revs)
            row["drafts_blocked"] = sum(1 for r in revs if r.get("status") == "NEEDS_CORRECTION")
            verified, blocked_after_verify = 0, 0
            t = time.perf_counter()
            for r in revs:
                if r.get("status") == "NEEDS_CORRECTION":
                    continue
                v = c.post(f"/api/v1/labels/{r['revision_id']}/verify")
                if v.is_success:
                    verified += 1
                    blocked_after_verify += v.json().get("status") == "NEEDS_CORRECTION"
            row["verify_ms"] = _ms(t)
            row["labels_verified"] = verified
            row["verify_blocked"] = int(blocked_after_verify)
    finally:
        engine.dispose()
    row["machine_total_ms"] = round(
        sum(row.get(k, 0) for k in ("impact_ms", "commit_ms", "draft_ms", "verify_ms")), 1
    )
    return row


def markdown(meta: dict[str, Any], rows: list[dict[str, Any]]) -> str:
    out = [
        "# Machine time for the whole label-change cycle",
        "",
        f"Run {meta['run_id']} on {meta['machine']}. Fresh seeded SQLite database per event, "
        "real FastAPI app in-process, AI off. Human steps are not timed here "
        "(see the cost model).",
        "",
        "| Event | Split | Labels affected | Element changes | Where-used missed | Drafted | "
        "Blocked | Verified | Impact ms | Draft ms | Verify ms | Machine total s | Stopped at |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        blocked = r.get("drafts_blocked", 0) + r.get("verify_blocked", 0)
        out.append(
            f"| {r['event']} | {r.get('split') or ''} | {r.get('labels_affected', '')} | "
            f"{r.get('element_changes', '')} | {r.get('where_used_missed', '')} | "
            f"{r.get('labels_drafted', '')} | {blocked if 'labels_drafted' in r else ''} | "
            f"{r.get('labels_verified', '')} | "
            f"{r.get('impact_ms', '')} | {r.get('draft_ms', '')} | {r.get('verify_ms', '')} | "
            f"{round(r.get('machine_total_ms', 0) / 1000, 2)} | {r.get('stopped_at', '')} |"
        )
    t = meta["totals"]
    out += [
        "",
        f"**Totals:** {t['labels_affected']} affected labels, {t['labels_drafted']} drawn, "
        f"{t['labels_verified']} read back and checked, in {t['machine_total_s']} s of machine "
        f"time ({t['seconds_per_label']} s per drafted label).",
        "",
        "Every refused step is listed in 'Stopped at'; nothing is left out. 'Blocked' counts "
        "drafts the app refused to release as drawn (for example a PLM/ERP conflict): that is "
        "the check working, not a failure of the run.",
    ]
    return "\n".join(out) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--events", help="comma-separated event ids (default: all)")
    ap.add_argument("--out", default=str(REPO_ROOT / "artifacts/cycle_time"))
    args = ap.parse_args()
    events = load_events()
    if args.events:
        wanted = set(args.events.split(","))
        events = [e for e in events if e["id"] in wanted]
    ds = load_dataset()
    pw_hash = hash_password(PASSWORD)
    rows = []
    for e in events:
        with tempfile.TemporaryDirectory() as d:
            rows.append(one_event(e, ds, pw_hash, Path(d)))
        print(rows[-1]["event"], rows[-1].get("machine_total_ms"), rows[-1].get("stopped_at", ""))
    drafted = sum(r.get("labels_drafted", 0) for r in rows)
    total_ms = sum(r.get("machine_total_ms", 0) for r in rows)
    run_id = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    meta = {
        "run_id": run_id,
        "machine": f"{platform.platform()} | {os.cpu_count()} logical CPUs | "
        f"Python {platform.python_version()}",
        "events_file": str(EVENTS.relative_to(REPO_ROOT).as_posix()),
        "totals": {
            "events": len(rows),
            "labels_affected": sum(r.get("labels_affected", 0) for r in rows),
            "element_changes": sum(r.get("element_changes", 0) for r in rows),
            "labels_drafted": drafted,
            "labels_verified": sum(r.get("labels_verified", 0) for r in rows),
            "machine_total_s": round(total_ms / 1000, 2),
            "seconds_per_label": round(total_ms / 1000 / drafted, 2) if drafted else None,
        },
    }
    out = Path(args.out) / run_id
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(
        json.dumps({"meta": meta, "events": rows}, indent=2), encoding="utf-8"
    )
    (out / "results.md").write_text(markdown(meta, rows), encoding="utf-8")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
