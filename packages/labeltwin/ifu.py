"""The IFU twin (scorecard phase 7, FR-82, ADR-054): which sections each instructions-for-use
document must have, from which product facts, and what a change does to the approved IFU.

One IFU per (market, language) covers every SKU sold there. A section is required when its
condition holds for ANY of those SKUs, and its approved text was written from the SET of values its
facts have across them. The closure against the approved IFU uses the label vocabulary:
UNMET (required, missing), ORPHAN_REVIEW (present, no longer required), VALUE_DRIFT (written from
facts that now have other values), UNKNOWN (a fact the condition reads has no single value).
Pure: no database, no network. The labels' own impact is not touched.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from labeltwin.compiler.changes import ChangeSpec, apply_change
from labeltwin.domain.catalog import ProductFamily
from labeltwin.rules.loader import DATA_DIR, Dataset, load_yaml

IFU_DIR = DATA_DIR / "ifu"
SECTIONS = IFU_DIR / "sections.yaml"
BASELINE = IFU_DIR / "baseline_ifu.yaml"
REVISION_SECTION = "IFU_REVISION"

Written = dict[str, list[Any]]  # fact -> sorted distinct values across the SKUs covered


@dataclass(frozen=True)
class Section:
    id: str
    title: str
    markets: tuple[str, ...]
    when: Any
    written_from: tuple[str, ...]
    cite: Mapping[str, str]
    revised_with_any_section: bool = False


@dataclass
class Closure:
    UNMET: list[str] = field(default_factory=list)
    ORPHAN_REVIEW: list[str] = field(default_factory=list)
    VALUE_DRIFT: list[str] = field(default_factory=list)
    UNKNOWN: list[str] = field(default_factory=list)

    def issues(self) -> set[tuple[str, str]]:
        return {(kind, key) for kind, keys in vars(self).items() for key in keys}

    def as_dict(self) -> dict[str, list[str]]:
        return {kind: sorted(keys) for kind, keys in vars(self).items() if keys}


def load_sections(path: Path = SECTIONS) -> list[Section]:
    return [
        Section(
            s["id"],
            s["title"],
            tuple(s["markets"]),
            s["when"],
            tuple(s["written_from"]),
            s["cite"],
            bool(s.get("revised_with_any_section", False)),
        )
        for s in load_yaml(path)["sections"]
    ]


def load_baseline(path: Path = BASELINE) -> dict[str, dict[str, Written]]:
    """Approved IFU per 'MARKET-language': section id -> the fact values it was written from."""
    raw: dict[str, dict[str, Written]] = load_yaml(path)["documents"]
    return raw


def documents(family: ProductFamily) -> dict[str, list[str]]:
    """'MARKET-language' -> the SKUs that IFU covers (SKUs with any variant there)."""
    out: dict[str, set[str]] = {}
    for ctx in family.variant_contexts():
        out.setdefault(f"{ctx['market']}-{ctx['language']}", set()).add(ctx["sku"])
    return {doc: sorted(skus) for doc, skus in sorted(out.items())}


def sku_facts(family: ProductFamily, revision: str) -> dict[str, dict[str, Any]]:
    """SKU-level facts (a CONFLICT reads as None)."""
    return {s.id: family.fact_view(s.id, revision, s.pack_levels[0].level) for s in family.skus}


def _sorted(values: set[Any]) -> list[Any]:
    return sorted(values, key=lambda v: (v is None, str(v)))


def required(
    sections: list[Section], facts: Mapping[str, Mapping[str, Any]], doc: str, skus: list[str]
) -> tuple[dict[str, Written], list[str]]:
    """Sections this IFU needs, with what each is written from; and sections whose condition reads
    a fact some SKU has no value for (UNKNOWN)."""
    market = doc.split("-")[0]
    need: dict[str, Written] = {}
    unknown: list[str] = []
    for s in sections:
        if market not in s.markets:
            continue
        if s.when != "always":
            seen = [facts[sku].get(s.when["fact"]) for sku in skus]
            if any(v is None for v in seen):
                unknown.append(s.id)
                continue
            if not any(v == s.when["eq"] for v in seen):
                continue
        written = {f: _sorted({facts[sku].get(f) for sku in skus}) for f in s.written_from}
        if any(None in values for values in written.values()):  # no single value to write from
            unknown.append(s.id)
            continue
        need[s.id] = written
    return need, unknown


def closure(
    sections: list[Section],
    approved: Mapping[str, Written],
    need: Mapping[str, Written],
    unknown: list[str],
) -> Closure:
    c = Closure(
        UNMET=sorted(set(need) - set(approved)),
        ORPHAN_REVIEW=sorted(set(approved) - set(need) - set(unknown)),
        VALUE_DRIFT=sorted(k for k in set(need) & set(approved) if need[k] != approved[k]),
        UNKNOWN=sorted(unknown),
    )
    revised = [s.id for s in sections if s.revised_with_any_section and s.id in need]
    if (c.UNMET or c.ORPHAN_REVIEW or c.VALUE_DRIFT) and revised:
        c.VALUE_DRIFT = sorted({*c.VALUE_DRIFT, *revised})
    return c


@dataclass(frozen=True)
class DocImpact:
    document: str
    skus: list[str]
    created: list[str]
    retired: list[str]
    value_changed: list[str]
    closure_before: Closure
    closure_after: Closure

    @property
    def new_issues(self) -> list[tuple[str, str]]:
        return sorted(self.closure_after.issues() - self.closure_before.issues())

    @property
    def impacted(self) -> bool:
        return bool(self.created or self.retired or self.value_changed or self.new_issues)

    def as_dict(self) -> dict[str, Any]:
        return {
            "document": self.document,
            "skus": self.skus,
            "created": self.created,
            "retired": self.retired,
            "value_changed": self.value_changed,
            "closure_before": self.closure_before.as_dict(),
            "closure_after": self.closure_after.as_dict(),
            "new_issues": [list(i) for i in self.new_issues],
        }


def impact(
    ds: Dataset,
    change: ChangeSpec,
    sections: list[Section] | None = None,
    baseline: Mapping[str, Mapping[str, Written]] | None = None,
) -> list[DocImpact]:
    """Every IFU the change affects. Rule changes alter no fact, so they reach no IFU here."""
    sections = load_sections() if sections is None else sections
    baseline = load_baseline() if baseline is None else baseline
    revision = ds.baseline.revision
    after_family, _ = apply_change(ds.family, ds.rules, revision, change)
    before, after = sku_facts(ds.family, revision), sku_facts(after_family, revision)
    out = []
    for doc, skus in documents(ds.family).items():
        need_before, unknown_before = required(sections, before, doc, skus)
        need_after, unknown_after = required(sections, after, doc, skus)
        approved = baseline.get(doc, {})
        d = DocImpact(
            doc,
            skus,
            sorted(set(need_after) - set(need_before)),
            sorted(set(need_before) - set(need_after)),
            sorted(
                k for k in set(need_before) & set(need_after) if need_before[k] != need_after[k]
            ),
            closure(sections, approved, need_before, unknown_before),
            closure(sections, approved, need_after, unknown_after),
        )
        if d.impacted:
            out.append(d)
    return out


def baseline_from(ds: Dataset, sections: list[Section] | None = None) -> dict[str, Any]:
    """The approved IFU set as written from the baseline facts (used once to freeze the file)."""
    sections = load_sections() if sections is None else sections
    facts = sku_facts(ds.family, ds.baseline.revision)
    return {
        doc: required(sections, facts, doc, skus)[0] for doc, skus in documents(ds.family).items()
    }
