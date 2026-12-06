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
import html
import json
import re
import sys
import urllib.request
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from labeltwin.domain.hashing import content_hash

OUT = Path(__file__).resolve().parents[1] / "data" / "sources"
UA = {"User-Agent": "labeltwin-prototype", "Accept-Encoding": "identity"}
ECFR_TITLES = "https://www.ecfr.gov/api/versioner/v1/titles.json"
ECFR_FULL = "https://www.ecfr.gov/api/versioner/v1/full/{date}/title-21.xml?part=801&section={s}"
ECFR_SECTIONS = ["801.1", "801.20", "801.30", "801.40", "801.109"]  # as in the cited snapshot
CELLAR = "https://publications.europa.eu/resource/celex/{celex}"
CELEX_OK = re.compile(r"^[03]2017R0745(?:-\d{8})?$")
NOTE = (
    "Fetched by scripts/fetch_sources.py; not reviewed. The source re-check compares it with the "
    "cited snapshot; a changed cited clause goes to review, and any rule fix goes through a "
    "governed change. The cited snapshot is never replaced by a fetch."
)

Fetcher = Callable[[str, dict[str, str]], bytes]


class FetchError(RuntimeError):
    pass


def http_get(url: str, headers: dict[str, str]) -> bytes:
    req = urllib.request.Request(url, headers=headers)  # noqa: S310  (fixed https URLs)
    with urllib.request.urlopen(req, timeout=120) as resp:  # noqa: S310
        data: bytes = resp.read()
        if resp.headers.get("Content-Encoding") == "gzip":
            import gzip

            data = gzip.decompress(data)
        return data


def _text(markup: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", markup))).strip()


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


# ---- eCFR ----


def latest_ecfr_date(get: Fetcher) -> str:
    """The date eCFR says title 21 is up to date as of."""
    titles = json.loads(get(ECFR_TITLES, {**UA, "Accept": "application/json"}))["titles"]
    title = next((t for t in titles if t.get("number") == 21), None)
    date = title.get("up_to_date_as_of") if title else None
    if not isinstance(date, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        raise FetchError("eCFR did not report an up-to-date date for title 21")
    return date


def fetch_ecfr(get: Fetcher, date: str) -> dict[str, Any]:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        raise FetchError(f"not a date: {date!r}")
    excerpts: dict[str, str] = {}
    for section in ECFR_SECTIONS:
        raw = get(ECFR_FULL.format(date=date, s=section), {**UA, "Accept-Encoding": "gzip"})
        text = _text(raw.decode("utf-8"))
        if not text:
            raise FetchError(f"eCFR returned no text for {section} on {date}")
        excerpts[section] = text
    return {
        "source_id": "ECFR-21-801",
        "provenance": "PUBLIC_FETCHED",
        "title": f"21 CFR Part 801 (selected sections), eCFR as of {date}",
        "url_pattern": ECFR_FULL.replace("{s}", "{section}"),
        "as_of": date,
        "retrieved_at": _now(),
        "license": "US Government work (public domain)",
        "note": NOTE,
        "excerpts": excerpts,
    }


# ---- EU MDR ----

_MARKERS = re.compile(r"[▼►]\s*[A-Z]\d*\b\s*|◄\s*")


def clean_mdr_text(markup: str) -> str:
    """Page text with consolidated-version markers (▼B, ►M1 … ◄) removed."""
    return re.sub(r"\s+", " ", _MARKERS.sub(" ", _text(markup))).strip()


def mdr_excerpts(text: str) -> dict[str, str]:
    """The provisions the cited snapshot holds, cut by the same start and end markers."""
    cuts = {
        "Article 20": ("Article 20 CE marking of conformity", "Article 21 "),
        "Article 27(1)-(4)": ("Article 27 Unique Device Identification system", " 5. "),
        "Annex I 23.2": ("23.2. Information on the label", "23.3."),
    }
    out: dict[str, str] = {}
    for clause, (start, end) in cuts.items():
        i = text.find(start)
        j = text.find(end, i + len(start)) if i >= 0 else -1
        if i < 0 or j < 0:
            raise FetchError(f"could not find {clause} in the fetched text; nothing was saved")
        out[clause] = text[i:j].strip()
    return out


def fetch_mdr(get: Fetcher, celex: str) -> dict[str, Any]:
    if not CELEX_OK.fullmatch(celex):
        raise FetchError(f"not a CELEX id of Regulation (EU) 2017/745: {celex!r}")
    url = CELLAR.format(celex=celex)
    raw = get(url, {**UA, "Accept": "application/xhtml+xml", "Accept-Language": "eng"})
    excerpts = mdr_excerpts(clean_mdr_text(raw.decode("utf-8")))
    stamp = celex.partition("-")[2]
    as_of = f"{stamp[:4]}-{stamp[4:6]}-{stamp[6:]}" if stamp else _now()[:10]
    kind = "consolidated version" if celex.startswith("0") else "original OJ text"
    return {
        "source_id": "EU-MDR-2017-745",
        "provenance": "PUBLIC_FETCHED",
        "title": f"Regulation (EU) 2017/745, {kind} (CELEX {celex}), selected provisions",
        "url": url,
        "as_of": as_of,
        "retrieved_at": _now(),
        "license": "EUR-Lex reuse policy (Commission Decision 2011/833/EU)",
        "note": NOTE,
        "excerpts": excerpts,
    }


# ---- saving ----


def save_version(sources_dir: Path, stem: str, doc: dict[str, Any]) -> tuple[Path, bool]:
    """Save `doc` as versions/<stem>/<as_of>-FETCHED.json. Returns (path, written)."""
    cited_path = sources_dir / f"{stem}.json"
    if not cited_path.is_file():
        raise FetchError(f"no cited snapshot {cited_path.name}: versions sit beside one")
    cited_id = json.loads(cited_path.read_text("utf-8")).get("source_id")
    if cited_id != doc["source_id"]:
        raise FetchError(
            f"source_id {doc['source_id']} does not match {cited_path.name} ({cited_id})"
        )
    doc = {**doc, "excerpts_sha256": content_hash(doc["excerpts"])}
    path = sources_dir / "versions" / stem / f"{doc['as_of']}-FETCHED.json"
    if path.resolve() == cited_path.resolve():  # defensive: the cited file is never written
        raise FetchError("refusing to write the cited snapshot")
    if path.exists():
        old = json.loads(path.read_text("utf-8"))
        if old.get("excerpts_sha256") == doc["excerpts_sha256"]:
            return path, False
        raise FetchError(f"{path.name} already exists with different text: not overwritten")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as fh:  # exclusive: never replaces
        fh.write(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")
    return path, True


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
