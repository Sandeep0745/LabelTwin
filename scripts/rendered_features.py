"""Extract rendered identity features from a frozen multi-family study database."""

import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pymupdf

from labeltwin.domain.hashing import content_hash
from labeltwin.domain.perception import Family
from labeltwin.evaluation.artwork_features import VERSION, compare, extract


def report(db, overrides):
    result = dict(
        extractor_version=VERSION,
        renderer=pymupdf.VersionBind,
        records=[],
        pairs=[],
        unsupported=[],
    )
    used = set()
    with closing(sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
        config = json.loads(conn.execute("SELECT data FROM protocol").fetchone()[0])
        result["run_id"] = content_hash(config)
        result["locator_hash"] = content_hash(overrides)
        for entry in config["families"]:
            family = Family.model_validate_json(json.dumps(entry["family"]))
            if family.digest() != entry["digest"]:
                raise ValueError("family digest mismatch")
            by_id = {art.variant_id: art for art in family.artwork}
            for arm, layout in entry["layouts"].items():
                items = []
                for sku, ref in layout.items():
                    art = by_id[ref["variant_id"]]
                    if ref != art.model_dump() or art.sku != sku:
                        raise ValueError("layout differs from frozen family")
                    key = art.pdf_hash
                    locator = overrides.get(key, dict(anchor=entry["prompts"][sku]))
                    used.add(key)
                    row = conn.execute("SELECT pdf FROM assets WHERE hash=?", (key,)).fetchone()
                    if row is None:
                        raise ValueError("missing frozen PDF")
                    try:
                        record, identity, image = extract(row[0], art, family.digest(), **locator)
                    except ValueError as exc:
                        if str(exc) == "artwork hash mismatch":
                            raise
                        result["unsupported"].append(
                            dict(
                                family=family.family_id,
                                arm=arm,
                                artwork=ref,
                                locator=locator,
                                reason=str(exc),
                            )
                        )
                        continue
                    result["records"].append(
                        dict(
                            feature_hash=record.digest(),
                            identity=identity,
                            locator=locator,
                            record=record.model_dump(mode="json"),
                        )
                    )
                    items.append((record, identity, image))
                result["pairs"].extend(
                    dict(family=family.family_id, condition=arm, **pair) for pair in compare(items)
                )
    if set(overrides) - used:
        raise ValueError("locator overrides contain unknown artwork hashes")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("db", type=Path)
    parser.add_argument(
        "--locators",
        type=Path,
        help="JSON mapping PDF hash to anchor and optional normalized swatch rectangle",
    )
    args = parser.parse_args()
    locators = json.loads(args.locators.read_text(encoding="utf-8-sig")) if args.locators else {}
    print(json.dumps(report(args.db, locators), ensure_ascii=True, allow_nan=False))


if __name__ == "__main__":
    main()
