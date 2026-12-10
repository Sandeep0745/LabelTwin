"""New UDI-DI after a change (MDR Annex VI Part C 3.9): which packs now need a new identifier.

The rule engine says what a label must carry given the facts. This is a different kind of
requirement: it depends on the CHANGE between two states of the product. 3.9 says a new UDI-DI is
required whenever a change could lead to misidentification, and lists the UDI database data
elements whose change does so. For each SKU and pack level this compares the facts before and after
the change on the elements the product data can express (`data/udi_di/triggers.yaml`) and reports:

  NEW_UDI_DI_REQUIRED  a listed element changed and the pack's GTIN did not
  NEW_UDI_DI_ASSIGNED  a listed element changed and the pack has a new GTIN
  UNKNOWN              a listed element became unknown: nobody can say whether it changed
  REVIEW_REQUIRED      no listed element changed, but a fact in `review_triggers` did: the first
                       sentence of 3.9 may apply, so a regulatory professional must decide

It never invents a GTIN: a UDI-DI is a number the manufacturer assigns. The list in 3.9 says "in
particular", so it is not exhaustive in the regulation, and three of its seven elements are not
modelled (see the data file). Pure: no database, no network. Written by an AI assistant; not
reviewed by a regulatory professional.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from labeltwin.compiler.changes import ChangeSpec, apply_change
from labeltwin.rules.loader import DATA_DIR, Dataset, load_yaml

UDI_DIR = DATA_DIR / "udi_di"
TRIGGERS = UDI_DIR / "triggers.yaml"
REQUIRED, ASSIGNED, UNKNOWN = "NEW_UDI_DI_REQUIRED", "NEW_UDI_DI_ASSIGNED", "UNKNOWN"
REVIEW = "REVIEW_REQUIRED"


@dataclass(frozen=True)
class Finding:
    sku: str
    pack_level: str
    status: str
    elements: tuple[str, ...]  # the 3.9 elements involved, e.g. "(d) packaged sterile"
    gtin_before: str | None
    gtin_after: str | None

    def as_dict(self) -> dict[str, Any]:
        return {
            "sku": self.sku,
            "pack_level": self.pack_level,
            "status": self.status,
            "elements": list(self.elements),
            "gtin_before": self.gtin_before,
            "gtin_after": self.gtin_after,
        }


def load_triggers(path: Path = TRIGGERS) -> dict[str, Any]:
    data: dict[str, Any] = load_yaml(path)
    return data


def classify(
    before: Mapping[str, Any],
    after: Mapping[str, Any],
    triggers: Mapping[str, str],
    review: Mapping[str, str] | None = None,
) -> tuple[str | None, tuple[str, ...]]:
    """Status and the 3.9 elements involved for one pack, from its facts before and after.

    Order: a listed element that changed decides; then a listed element that became unknown;
    then a review trigger (never decided by the code). No GTIN is ever invented."""
    changed, unknown = [], []
    for fact, label in triggers.items():
        b, a = before.get(fact), after.get(fact)
        if a is None and b is not None:
            unknown.append(label)  # became unknown: cannot be decided
        elif a != b and a is not None:
            changed.append(label)
    if changed:
        gtin_new = after.get("approved_gtin") not in (None, before.get("approved_gtin"))
        return (ASSIGNED if gtin_new else REQUIRED), tuple(changed)
    if unknown:
        return UNKNOWN, tuple(unknown)
    flagged = [
        label
        for fact, label in (review or {}).items()
        if before.get(fact) != after.get(fact) and (fact in before or fact in after)
    ]
    if flagged:
        return REVIEW, tuple(flagged)
    return None, ()


def impact(
    ds: Dataset, change: ChangeSpec, triggers: Mapping[str, str] | None = None
) -> list[Finding]:
    """The (SKU, pack level) pairs that need a new UDI-DI, or may. Rule changes alter no fact."""
    data = load_triggers()
    review = data.get("review_triggers", {}) if triggers is None else {}
    triggers = data["triggers"] if triggers is None else triggers
    revision = ds.baseline.revision
    after_family, _ = apply_change(ds.family, ds.rules, revision, change)
    out = []
    for sku in ds.family.skus:
        for pack in sku.pack_levels:
            level = pack.level.value
            before = ds.family.fact_view(sku.id, revision, level)
            after = after_family.fact_view(sku.id, revision, level)
            status, elements = classify(before, after, triggers, review)
            if status:
                out.append(
                    Finding(
                        sku.id,
                        level,
                        status,
                        elements,
                        before.get("approved_gtin"),
                        after.get("approved_gtin"),
                    )
                )
    return out
