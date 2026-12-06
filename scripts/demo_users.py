"""Create the demo accounts (FR-51: no public registration; roles are assigned here only).

Usage: uv run python scripts/demo_users.py [--reset-passwords]

Passwords come from DEMO_USER_PASSWORD if set (one shared local test password); otherwise a random
password per user is generated and written to artifacts/demo-users.txt (git-ignored), never
printed. SIMULATED accounts for a synthetic demo; refuses to run outside development unless
DEMO_USER_PASSWORD is set explicitly.
"""

import argparse
import os
import secrets
import sys

from sqlalchemy.orm import sessionmaker

from labeltwin.domain.enums import Role
from labeltwin_api.auth import hash_password
from labeltwin_api.config import REPO_ROOT, get_settings
from labeltwin_api.db import models as m
from labeltwin_api.db.session import get_engine

USERS = [
    ("engineer", Role.ENGINEER, "Demo Engineer (simulated)"),
    ("ra", Role.RA, "Demo RA Reviewer (simulated)"),
    ("qa", Role.QA, "Demo QA Reviewer (simulated)"),
    ("auditor", Role.AUDITOR, "Demo Auditor (simulated)"),
    ("operator", Role.OPERATOR, "Demo Operator (simulated)"),
]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reset-passwords", action="store_true")
    args = parser.parse_args()
    shared = os.environ.get("DEMO_USER_PASSWORD")
    if get_settings().app_env not in {"development", "test"} and not shared:
        print("Refused: set DEMO_USER_PASSWORD explicitly outside development.", file=sys.stderr)
        return 1
    written: list[str] = []
    with sessionmaker(bind=get_engine())() as session:
        for uid, role, name in USERS:
            user = session.get(m.User, uid)
            if user is not None and not args.reset_passwords:
                print(f"  {uid:9} exists ({user.role.value}); unchanged")
                continue
            password = shared or secrets.token_urlsafe(12)
            if user is None:
                session.add(
                    m.User(
                        id=uid, role=role, display_name=name, password_hash=hash_password(password)
                    )
                )
            else:
                user.password_hash, user.role, user.disabled_at = (
                    hash_password(password),
                    role,
                    None,
                )
            written.append(
                f"{uid}\t{role.value}\t{password if not shared else '(DEMO_USER_PASSWORD)'}"
            )
            print(f"  {uid:9} {role.value:9} {'created' if user is None else 'password reset'}")
        session.commit()
    if written:
        out = REPO_ROOT / "artifacts" / "demo-users.txt"
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(
                "# user\trole\tpassword (local synthetic demo only)\n" + "\n".join(written) + "\n"
            )
        print(f"Credentials written to {out.relative_to(REPO_ROOT)} (git-ignored).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
