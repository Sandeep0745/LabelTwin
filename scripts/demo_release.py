"""Release the 7 Fr reference pouch in the dev database so Line Check works on a fresh demo.

On a freshly seeded demo no label has released LabelTwin artwork (the seeded revision C labels are
data only), so Line Check refuses every work order. Run this ON PURPOSE, once, after
`dev.py seed` and before handing the demo over. It releases CVC-7020-20-1L US unit and shelf
(the 7 Fr pouch the sibling and line-check story scans) through the real API, in-process: no
server, no network.

Every step goes through the normal gate and the audit ledger: the engineer drafts, the label is
verified (it stops before any sign-off if it does not verify), the demo RA and QA accounts sign
the artifact hash and QA releases. The sign-offs are made by this script with the simulated demo
accounts, NOT by a person reviewing the label; every reason says so. A label that already has
released LabelTwin artwork is skipped. Demo A (US MR change) still affects the same 8 labels.

Passwords are read from artifacts/demo-users.txt (git-ignored; written by scripts/demo_users.py).

Usage: uv run python scripts/dev.py demo-release
"""

import sys
import uuid
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from labeltwin_api.config import REPO_ROOT

VARIANTS = ("CVC-7020-20-1L:unit:US-en", "CVC-7020-20-1L:shelf:US-en")
REASON = (
    "Pre-release for the demo by scripts/demo_release.py with the demo accounts; not a human review"
)
USERS_FILE = REPO_ROOT / "artifacts" / "demo-users.txt"
CSRF = {"X-LabelTwin-CSRF": "1"}


class DemoReleaseError(RuntimeError):
    pass


def _idem() -> dict[str, str]:
    return {"Idempotency-Key": str(uuid.uuid4())}


def _released(c: TestClient) -> set[str]:
    rows: list[dict[str, Any]] = c.get("/api/v1/labels?limit=200").json()
    return {r["variant_id"] for r in rows if r["status"] == "RELEASED" and not r["sandbox"]}


def release_variants(
    c: TestClient, passwords: Mapping[str, str], variants: Sequence[str] = VARIANTS
) -> list[tuple[str, str | None]]:
    """Release each variant; returns (variant_id, revision_id), revision None if skipped."""

    def login(uid: str) -> None:
        c.cookies.clear()
        r = c.post("/api/v1/auth/login", json={"user_id": uid, "password": passwords.get(uid)})
        if r.status_code != 200:
            raise DemoReleaseError(f"sign-in as {uid} failed ({r.status_code}); nothing released")

    def ok(r: Any, what: str) -> dict[str, Any]:
        if r.status_code >= 400:
            raise DemoReleaseError(f"{what} failed ({r.status_code}): {r.text[:300]}")
        body: dict[str, Any] = r.json()
        return body

    done: list[tuple[str, str | None]] = []
    login("engineer")
    already = _released(c)
    for vid in variants:
        if vid in already:
            done.append((vid, None))
            continue
        login("engineer")
        rid = ok(c.post("/api/v1/labels/draft", json={"variant_id": vid}), f"{vid}: draft")[
            "revision_id"
        ]
        v = ok(c.post(f"/api/v1/labels/{rid}/verify"), f"{vid}: verify")
        if v["status"] != "PENDING_RA":
            raise DemoReleaseError(
                f"{vid}: verification gave {v['verdict']} / {v['status']}; nothing was signed"
            )
        for uid in ("ra", "qa"):
            login(uid)
            body = {
                "decision": "APPROVE",
                "reason": REASON,
                "password": passwords.get(uid),
                "artifact_hash": v["artifact_hash"],
            }
            ok(
                c.post(f"/api/v1/approvals/{rid}/decision", json=body, headers=_idem()),
                f"{vid}: {uid} sign-off",
            )
        r = ok(c.post(f"/api/v1/labels/{rid}/release", headers=_idem()), f"{vid}: release")
        if r.get("status") != "RELEASED":
            raise DemoReleaseError(f"{vid}: release returned {r.get('status')}")
        done.append((vid, rid))
    c.cookies.clear()
    return done


def read_passwords(path: Path = USERS_FILE) -> dict[str, str]:
    if not path.is_file():
        raise DemoReleaseError(f"{path} not found: run `uv run python scripts/dev.py users` first")
    out: dict[str, str] = {}
    for line in path.read_text("utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            user, _role, password = line.split("\t")[:3]
            out[user.strip()] = password.strip()
    return out


def main() -> int:
    from labeltwin_api.main import create_app

    try:
        passwords = read_passwords()
        with TestClient(create_app(), headers=CSRF) as c:
            done = release_variants(c, passwords)
    except DemoReleaseError as exc:
        print(f"stopped: {exc}", file=sys.stderr)
        return 1
    for vid, rid in done:
        print(f"{vid}: " + (f"released as {rid}" if rid else "already released, skipped"))
    print("Line Check can now issue work orders for these packs.")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    raise SystemExit(main())
