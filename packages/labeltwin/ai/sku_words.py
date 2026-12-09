"""Which products a plain description can mean (FR-66, ADR-041): "the 15 cm triple lumen catheter".

`describe` takes length, lumens, gauge and kind from the product facts, so a new SKU needs no new
code. `read_description` finds the same attributes in a request with fixed patterns, no model, and
keeps the products that fit ALL of them. An attribute no product has ("18 cm") leaves none: the
caller reports that and never falls back to the nearest one.
"""

import re
from dataclasses import dataclass
from typing import Any

from labeltwin.domain.catalog import ProductFamily

_KINDS = {
    "catheter": r"catheters?|cvcs?|central (?:venous )?lines?",
    "ruler": r"rulers?",
}
_NUMBER_WORDS = {
    "single": 1, "mono": 1, "one": 1, "double": 2, "dual": 2, "two": 2, "triple": 3, "tri": 3,
    "three": 3, "quad": 4, "quadruple": 4, "four": 4, "five": 5, "ten": 10, "twelve": 12,
    "fifteen": 15, "sixteen": 16, "eighteen": 18, "twenty": 20, "twenty-five": 25, "thirty": 30,
}  # fmt: skip
_N = r"(?:\d+(?:[.,]\d+)?|" + "|".join(sorted(_NUMBER_WORDS, key=len, reverse=True)) + ")"
# One value or a short list before the unit: "15 cm", "15cm", "15 cm and 20 cm", "15 or 20 cm".
_LIST = rf"(?<![\w.,-])({_N}(?:\s*(?:,|/|and|or|&)\s*{_N})*)"
# A size of the label itself ("10 x 15 cm", "10 cm wide") is not a product length.
_LENGTH = re.compile(
    r"(?<!x)(?<!x )(?<!×)(?<!× )(?<!by )"
    + _LIST
    + r"[\s-]*(cm|centimet(?:er|re)s?|mm|millimet(?:er|re)s?)\b"
    + r"(?!\s*(?:wide|high|tall|x\b|×|by\b))",
    re.I,
)
_LUMENS = re.compile(_LIST + r"[\s-]*(?:lumens?|lumina)\b", re.I)
_LUMENS_AFTER = re.compile(rf"\blumens?(?:\s+count)?\s*[:=]\s*({_N})\b", re.I)
_GAUGE = re.compile(_LIST + r"[\s-]*(?:fr|f)\b", re.I)
_GAUGE_FRENCH = re.compile(_LIST + r"[\s-]*french\b", re.I)
_NOUN = r"(?:rulers?|catheters?|cvcs?|one|version|model)\b"
_SIZE = re.compile(
    # not "as long as", "no longer", "short shelf life", "long-term", "too short for the catheter"
    r"(?<!as )(?<!how )(?<!so )(?<!no )(?<!any )\b(short|long)(?:er)?\b"
    r"(?![\s-]+(?:as|shelf|term|time|life)\b)"
    rf"(?=(?:[\s-]+(?!(?:for|on|of|in|to|and)\b)[\w-]+){{0,4}}?\s+{_NOUN})"
    r"|\b(?:rulers?|catheters?|cvcs?)\s*[,(:-]\s*(?:the\s+)?(short|long)\b",
    re.I,
)


@dataclass(frozen=True)
class SkuDescription:
    sku: str
    product_id: str
    kind: str  # "catheter", "ruler" or "" when the family name says neither
    length_cm: float | None = None
    lumens: float | None = None
    gauge_fr: float | None = None
    size: str | None = None  # "short" or "long"
    size_from_name: bool = False  # the product's own name says it; otherwise it was compared

    def text(self) -> str:
        """For the prompt: "catheter, 15 cm, 3 lumens, 7 Fr, short"."""
        parts = [self.kind]
        if self.length_cm is not None:
            parts.append(f"{self.length_cm:g} cm")
        if self.lumens is not None:
            parts.append(f"{self.lumens:g} lumen" + ("" if self.lumens == 1 else "s"))
        if self.gauge_fr is not None:
            parts.append(f"{self.gauge_fr:g} Fr")
        if self.size:
            parts.append(self.size)
        return ", ".join(p for p in parts if p)


def describe(family: ProductFamily, revision: str) -> tuple[SkuDescription, ...]:
    """Each SKU's attributes from its resolved facts; a fact in CONFLICT or missing is left out."""
    name = family.family.casefold()
    kind = next((k for k, p in _KINDS.items() if re.search(rf"\b(?:{p})\b", name)), "")
    facts: dict[str, dict[str, Any]] = {
        s.id: {k: f.value for k, f in family.resolved_facts(s.id, revision).items()}
        for s in family.skus
        if any(x.revision == revision for x in s.snapshots)
    }
    lengths = sorted({v for f in facts.values() if (v := f.get("length_cm")) is not None})
    out = []
    for sku, f in facts.items():
        own = re.search(r"\b(short|long)\b", str(f.get("device_name") or ""), re.I)
        size = own.group(1).casefold() if own else None
        # With exactly two lengths, "the long one" has one meaning.
        if size is None and len(lengths) == 2 and f.get("length_cm") is not None:
            size = "short" if f["length_cm"] == lengths[0] else "long"
        out.append(
            SkuDescription(
                sku=sku,
                product_id=family.product_id,
                kind=kind,
                length_cm=f.get("length_cm"),
                lumens=f.get("lumen_count"),
                gauge_fr=f.get("french_size"),
                size=size,
                size_from_name=own is not None,
            )
        )
    return tuple(out)


@dataclass(frozen=True)
class DescriptionReading:
    said: tuple[str, ...] = ()  # what was recognised, e.g. ("15 cm", "3 lumens")
    skus: tuple[str, ...] = ()  # products that fit all of it
    products: tuple[str, ...] = ()  # families named by a word such as "catheter"
    several: bool = False  # the request gave two values for one attribute
    mixed: bool = False  # ... for two attributes: which pairs are meant is not read
    compared_size: str | None = None  # "long" was worked out by comparing lengths
    spans: tuple[tuple[int, int], ...] = ()  # text used here, so "7 French" is not a language


def _numbers(text: str) -> set[float]:
    return {
        float(_NUMBER_WORDS.get(n.casefold()) or n.replace(",", "."))
        for n in re.findall(_N, text, re.I)
    }


def kinds_named(text: str) -> set[str]:
    return {k for k, p in _KINDS.items() if re.search(rf"\b(?:{p})\b", text, re.I)}


def read_description(text: str, known: tuple[SkuDescription, ...]) -> DescriptionReading:
    if not known:
        return DescriptionReading()
    wanted: dict[str, set[Any]] = {}
    spans: list[tuple[int, int]] = []

    for m in _LENGTH.finditer(text):
        scale = 10 if m.group(2).casefold().startswith("m") else 1
        wanted.setdefault("length_cm", set()).update(n / scale for n in _numbers(m.group(1)))
    for pattern in (_LUMENS, _LUMENS_AFTER):
        for m in pattern.finditer(text):
            wanted.setdefault("lumens", set()).update(_numbers(m.group(1)))
    for m in _GAUGE.finditer(text):
        wanted.setdefault("gauge_fr", set()).update(_numbers(m.group(1)))
    # "7 French" is a gauge only if some product has it; "2 French labels" is a language.
    gauges = {d.gauge_fr for d in known}
    for m in _GAUGE_FRENCH.finditer(text):
        if (numbers := _numbers(m.group(1))) <= gauges:
            wanted.setdefault("gauge_fr", set()).update(numbers)
            spans.append(m.span())
    for m in _SIZE.finditer(text):
        wanted.setdefault("size", set()).add((m.group(1) or m.group(2)).casefold())

    kinds = kinds_named(text)
    products = {d.product_id for d in known if d.kind in kinds}
    if not wanted:
        return DescriptionReading(products=tuple(sorted(products)), spans=tuple(spans))

    pool = [d for d in known if not kinds or d.kind in kinds]
    fits = [d for d in pool if all(getattr(d, name) in vs for name, vs in wanted.items())]
    # "18 cm or 20 cm": one value exists nowhere, so the other must not be chosen silently.
    if any(vs - {getattr(d, name) for d in pool} for name, vs in wanted.items()):
        fits = []
    units = {"length_cm": "{:g} cm", "lumens": "{:g} lumen(s)", "gauge_fr": "{:g} Fr", "size": "{}"}
    size_only = "size" in wanted and "length_cm" not in wanted
    compared = size_only and any(not d.size_from_name for d in fits)
    return DescriptionReading(
        said=tuple(units[name].format(v) for name, vs in wanted.items() for v in sorted(vs)),
        skus=tuple(sorted(d.sku for d in fits)),
        products=tuple(sorted(products)),
        several=any(len(vs) > 1 for vs in wanted.values()),
        mixed=sum(len(vs) > 1 for vs in wanted.values()) > 1,
        compared_size=", ".join(sorted(wanted["size"])) if compared else None,
        spans=tuple(spans),
    )
