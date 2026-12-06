"""Validate data/ and load it into the configured database.

Usage: uv run python scripts/seed_demo.py [--reset]
"""

import argparse
import sys

from sqlalchemy.orm import sessionmaker

from labeltwin.rules.loader import DatasetError, load_dataset
from labeltwin_api.db.session import get_engine
from labeltwin_api.seed import SeedRefused, add_ruler, seed_demo


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reset", action="store_true", help="replace existing demo data")
    parser.add_argument("--add-ruler", action="store_true", help="add WR-83 to an existing demo")
    args = parser.parse_args()
    try:
        ds = load_dataset()
    except DatasetError as exc:
        print(f"Dataset invalid; nothing written:\n{exc}", file=sys.stderr)
        return 1
    engine = get_engine()
    with sessionmaker(bind=engine)() as session:
        try:
            if args.add_ruler:
                add_ruler(session, ds)
                session.commit()
                return 0
            report = seed_demo(session, ds, reset=args.reset, include_ruler=True)
        except SeedRefused as exc:
            print(f"Refused: {exc}", file=sys.stderr)
            return 1
    print(f"Seeded {engine.dialect.name} database:")
    for table, n in report.counts.items():
        print(f"  {table:18} {n}")
    print("Rule status:")
    for key, status in report.rule_status.items():
        print(f"  {key:28} {status}")
    if not any(s == "ACTIVE_FOR_DEMO" for s in report.rule_status.values()):
        print(
            "No rule is ACTIVE_FOR_DEMO yet: citations need human verification "
            "(docs/citation-review.md)."
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
