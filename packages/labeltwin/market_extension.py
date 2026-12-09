"""Market extensions: a language added to a market as an overlay (scorecard phase 5, ADR-055).

`with_extension(ds, path)` returns a copy of the dataset in which the extension's language is one
more language of its market: in the family, in that market's baseline label sets and in the phrase
library (as DRAFT_PENDING_REVIEW texts). Nothing on disk changes, and the frozen family, answer
keys and evaluation results never see it.
"""

import dataclasses
from pathlib import Path
from typing import Any

from labeltwin.domain.catalog import BaselineLabels, PhraseLibrary, ProductFamily
from labeltwin.rules.loader import DATA_DIR, Dataset, load_yaml

EXTENSIONS = DATA_DIR / "market_extensions"
GREEK = EXTENSIONS / "eu-el.yaml"
DRAFT_NOTE = "Market extension draft (AI-written, not linguist-validated); an RA must approve it."


def load_extension(path: Path) -> dict[str, Any]:
    ext: dict[str, Any] = load_yaml(path)
    return ext


def with_extension(ds: Dataset, path: Path = GREEK) -> Dataset:
    ext = load_extension(path)
    lang, market = ext["language"], ext["market"]

    family = ds.family.model_dump(mode="json")
    for m in family["markets"]:
        if m["jurisdiction"] == market and lang not in m["languages"]:
            m["languages"].append(lang)
    # A SKU with a variant_scope keeps it: it gets the language only if its scope lists it.

    baseline = ds.baseline.model_dump(mode="json")
    for label_set in baseline["label_sets"]:
        if label_set["market"] == market and lang not in label_set["languages"]:
            label_set["languages"].append(lang)

    library = ds.library.model_dump(mode="json")
    by_key = {p["key"]: p for p in library["phrases"]}
    unknown = sorted(set(ext["phrases"]) - set(by_key))
    if unknown:
        raise ValueError(f"{path.name}: no such phrase in the library: {unknown}")
    for key, text in ext["phrases"].items():
        by_key[key]["translations"].setdefault(
            lang, {"text": text, "status": "DRAFT_PENDING_REVIEW", "notes": DRAFT_NOTE}
        )

    return dataclasses.replace(
        ds,
        family=ProductFamily.model_validate(family),
        baseline=BaselineLabels.model_validate(baseline),
        library=PhraseLibrary.model_validate(library),
    )
