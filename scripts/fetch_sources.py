"""Fetch official regulation text as a NEW saved version for the source re-check (FR-48, ADR-032 g).

Network calls: run only with the user's OK.

  - 21 CFR Part 801 sections via the eCFR versioner API, at the latest date eCFR reports for
    title 21 (or --ecfr-date), the same sections the cited snapshot holds;
  - Regulation (EU) 2017/745 provisions via the EU Publications Office (CELLAR) endpoint, for an
    explicit CELEX id (--mdr-celex), e.g. a consolidated version 02017R0745-YYYYMMDD
    (EUR-Lex itself serves a bot challenge to scripts).

What it writes: data/sources/versions/<name>/<as_of>-FETCHED.json, provenance PUBLIC_FETCHED
(fetched by script, not reviewed). It NEVER writes the cited snapshots data/sources/<name>.json
that the rules' evidence_ref points to: those change only by hand, through a governed rule
change. An existing version with the same text is left as it is; a different file under the same
name is refused, not overwritten. If any cited clause cannot be found, nothing is written.

The FDA MR guidance is not fetched: fda.gov refuses scripted downloads. Its excerpt file was made
once on 2026-11-21 from the official PDF (see that file's `method`).

Usage:
  uv run python scripts/fetch_sources.py --ecfr [--ecfr-date YYYY-MM-DD]
  uv run python scripts/fetch_sources.py --mdr-celex 02017R0745-YYYYMMDD
"""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from labeltwin_api.source_fetch import (
    Fetcher,
    FetchError,
    clean_mdr_text,
    fetch_ecfr,
    fetch_mdr,
    http_get,
    latest_ecfr_date,
    mdr_excerpts,
    save_version,
)

__all__ = ["FetchError", "clean_mdr_text", "fetch_ecfr", "fetch_mdr", "mdr_excerpts"]
OUT = Path(__file__).resolve().parents[1] / "data" / "sources"


def main(
    argv: Sequence[str] | None = None, get: Fetcher = http_get, sources_dir: Path = OUT
) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    ap.add_argument("--ecfr", action="store_true", help="fetch 21 CFR 801 (latest eCFR date)")
    ap.add_argument("--ecfr-date", help="fetch 21 CFR 801 as of this date (YYYY-MM-DD)")
    ap.add_argument("--mdr-celex", help="fetch EU MDR for this CELEX id")
    args = ap.parse_args(argv)
    if not (args.ecfr or args.ecfr_date or args.mdr_celex):
        print("nothing to fetch: pass --ecfr, --ecfr-date or --mdr-celex", file=sys.stderr)
        return 2
    try:
        jobs: list[tuple[str, dict[str, Any]]] = []
        if args.ecfr or args.ecfr_date:
            date = args.ecfr_date or latest_ecfr_date(get)
            jobs.append(("ecfr-21-801", fetch_ecfr(get, date)))
        if args.mdr_celex:
            jobs.append(("eu-mdr-2017-745", fetch_mdr(get, args.mdr_celex)))
        for stem, doc in jobs:
            path, written = save_version(sources_dir, stem, doc)
            state = "saved" if written else "unchanged (same text already saved)"
            print(f"{stem}: {state} {path.relative_to(sources_dir.parent)}")
    except FetchError as exc:
        print(f"stopped: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    raise SystemExit(main())
