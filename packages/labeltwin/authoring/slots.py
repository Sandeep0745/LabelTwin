"""Engine 2, step 1: turn compiled obligations into concrete label slots (system_design §3.4;
FR-30, FR-33, FR-35). Content comes only from approved facts, the phrase library (with each
phrase's review status) and symbol references; nothing is generated freely, and no AI is called.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import date
from typing import Any, Literal

from labeltwin.authoring.symbols import drawable
from labeltwin.compiler.model import CompiledSet
from labeltwin.domain.catalog import DEFAULT_HEADER, PhraseLibrary, ProductFamily, header_fields
from labeltwin.domain.gs1 import AIS, build_hri
from labeltwin.rules.loader import Dataset

SlotKind = Literal["text", "phrase", "symbol", "barcode"]

# Fact-valued symbol obligations map to an approved phrase + symbol (system_design §3.4 step 2).
METHOD_MAP: dict[str, dict[str, tuple[str, str]]] = {
    "STERILE_INDICATION": {
        "EO": ("STERILE_EO", "STERILE_EO"),
        "RADIATION": ("STERILE_R", "STERILE_R"),
        "STEAM": ("STERILE_STEAM", "STERILE_STEAM"),
    },
}
# EU labels show whose name and address follows with a symbol instead of words, so nothing has to
# be translated. The rules require the text only; the symbol is presentation (ADR-038).
MARKERS: dict[str, dict[str, str]] = {
    "EU": {"MANUFACTURER_NAME": "MANUFACTURER", "AUTHORISED_REP_NAME": "AUTHORISED_REP"},
}
# Symbols printed with the value they announce; every other symbol stands alone (ADR-038).
VALUE_SYMBOLS = frozenset({"LOT", "USE_BY"})
# Content printed for identification but not (yet) required by any encoded rule (M-11 coverage gap).
# Listed as reviewed exceptions so closure does not flag them as orphans.
NON_OBLIGATION_KEYS = frozenset({"DEVICE_IDENTIFICATION"})


class _Fill(dict[str, Any]):
    """format_map helper: a field with no value prints '?' (the plan is blocked anyway)."""

    def __missing__(self, key: str) -> str:
        return "?"


@dataclass(frozen=True)
class ProductionData:
    """Fixed synthetic production run so artwork is deterministic (requirement.md M-6)."""

    lot: str = "DEMO-LOT-001"
    manufactured_on: date = date(2026, 11, 30)

    def expiry(self, shelf_life_months: int) -> date:
        month_index = self.manufactured_on.month - 1 + shelf_life_months
        year = self.manufactured_on.year + month_index // 12
        month = month_index % 12 + 1
        day = min(
            self.manufactured_on.day,
            [31, 29 if year % 4 == 0 else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1],
        )
        return date(year, month, day)


DEMO_PRODUCTION = ProductionData()


@dataclass(frozen=True)
class Slot:
    element_key: str
    kind: SlotKind
    text: str  # exactly the text that must appear on the label for this element
    value: Any  # the obligation's required value (for closure of the rendered label)
    phrase_key: str | None = None
    phrase_status: str | None = None
    symbol_key: str | None = None
    schematic: bool = False
    obligation: bool = True
    justifications: tuple[str, ...] = ()
    gs1: Mapping[str, str] | None = None  # barcode slots: AI -> value


@dataclass(frozen=True)
class SlotPlan:
    slots: tuple[Slot, ...]
    issues: tuple[tuple[str, str], ...] = field(
        default=()
    )  # (element_key, problem): blocks authoring
    missing_phrases: tuple[str, ...] = ()  # library phrases with no text in this language

    def printable_fields(self) -> dict[tuple[str, str], str]:
        """Fields that determine printed content, excluding review and justification metadata."""
        fields = {}
        for slot in self.slots:
            key = slot.element_key
            if slot.gs1 is not None:
                for ai, value in slot.gs1.items():
                    fields[key, f"Barcode {AIS[ai].name.lower()} ({ai})"] = value
            else:
                field = "Printed header" if key == "DEVICE_IDENTIFICATION" else "Printed text"
                fields[key, field] = slot.text
            if slot.symbol_key is not None:
                fields[key, "Printed symbol"] = slot.symbol_key
        return fields


def plan_variant(
    ds: Dataset, family: ProductFamily, compiled: CompiledSet, facts: Mapping[str, Any]
) -> SlotPlan:
    """Use the same family header, template and synthetic production run for impact and drafting."""
    ctx = compiled.context
    return resolve_slots(
        compiled,
        facts,
        ds.library,
        family.sku(ctx.sku).catalog_no,
        ds.templates[ctx.pack_level].slot_order,
        DEMO_PRODUCTION,
        family.header_template,
    )


def resolve_slots(
    compiled: CompiledSet,
    facts: Mapping[str, Any],
    library: PhraseLibrary,
    catalog_no: str,
    slot_order: list[str],
    production: ProductionData,
    header_template: str = DEFAULT_HEADER,
) -> SlotPlan:
    lang = compiled.context.language
    issues: list[tuple[str, str]] = []
    missing: list[str] = []
    # ADR-026: the header is the family's approved description; a field with no value blocks
    # drafting instead of printing 'None' (FieldScale WR-83 review, 23 Nov).
    values = {**facts, "catalog_no": catalog_no}
    no_value = [f for f in header_fields(header_template) if values.get(f) is None]
    if no_value:
        issues.append(
            (
                "DEVICE_IDENTIFICATION",
                f"header field(s) {', '.join(no_value)} have no value for this product: set the "
                "family's label_header to its approved description",
            )
        )
    slots: list[Slot] = [
        Slot(
            element_key="DEVICE_IDENTIFICATION",
            kind="text",
            obligation=False,
            value=None,
            text=header_template.format_map(
                _Fill((k, v) for k, v in values.items() if v is not None)
            ),
        )
    ]

    def phrase_text(key: str) -> tuple[str, str | None]:
        phrase = library.phrase(key)
        tr = phrase.translations.get(lang) if phrase else None
        if tr is None:
            issues.append((key, f"no approved-library text for phrase {key} in {lang!r}"))
            missing.append(key)
            return "", None
        return tr.text, tr.status

    order = {k: i for i, k in enumerate(slot_order)}
    for key, ob in sorted(
        compiled.obligations.items(), key=lambda kv: (order.get(kv[0], len(order)), kv[0])
    ):
        just = tuple(sorted(ob.justifications))
        value = ob.required_value
        if key == "DEVICE_IDENTIFICATION":
            # ADR-056 (MDR 23.2(a)): a rule asking for the device name justifies the header that
            # already prints it, instead of printing the name a second time.
            header = slots[0]
            if str(value) not in header.text:
                issues.append((key, f"the header does not contain the device name {value!r}"))
            slots[0] = replace(header, obligation=True, value=value, justifications=just)
            continue
        if ob.element_type == "machine_readable_and_hri":
            elements = [("01", str(value))]
            if facts.get("has_expiration_date") and isinstance(facts.get("shelf_life_months"), int):
                try:
                    expiry = production.expiry(facts["shelf_life_months"])
                except (ValueError, OverflowError):
                    issues.append((key, "shelf life produces an invalid expiry date"))
                    continue
                elements.append(("17", expiry.strftime("%y%m%d")))
            if facts.get("has_lot_or_batch_number"):
                elements.append(("10", production.lot))
            hri = build_hri(elements)
            slots.append(Slot(key, "barcode", hri, value, justifications=just, gs1=dict(elements)))
        elif isinstance(value, dict) and "phrase_key" in value:
            text, status = phrase_text(value["phrase_key"])
            slots.append(
                Slot(
                    key,
                    "phrase",
                    text,
                    value,
                    phrase_key=value["phrase_key"],
                    phrase_status=status,
                    justifications=just,
                )
            )
        elif isinstance(value, dict) and "symbol_key" in value:
            sym = library.symbol(value["symbol_key"])
            if sym is None:
                issues.append((key, f"unknown symbol {value['symbol_key']}"))
                continue
            if sym.key not in drawable():
                issues.append((key, f"symbol {sym.key} has no drawing (authoring/symbols.py)"))
                continue
            # Symbols are language-neutral: never print an English meaning on a DE/FR label.
            if sym.key == "USE_BY":
                # The use-by date as YYYY-MM-DD (21 CFR 801.18(a); also meets MDR 23.2(i)'s
                # 'at least year and month'), from the same expiry the barcode's AI (17) carries.
                shelf_life = facts.get("shelf_life_months")
                if not isinstance(shelf_life, int):
                    issues.append((key, "no shelf_life_months: the use-by date cannot be printed"))
                    continue
                try:
                    caption = production.expiry(shelf_life).isoformat()
                except (ValueError, OverflowError):
                    issues.append((key, "shelf life produces an invalid expiry date"))
                    continue
            else:
                caption = production.lot if sym.key == "LOT" else ""
            slots.append(
                Slot(
                    key,
                    "symbol",
                    caption,
                    value,
                    symbol_key=sym.key,
                    schematic=sym.schematic_placeholder,
                    justifications=just,
                )
            )
        elif key in METHOD_MAP:
            mapped = METHOD_MAP[key].get(str(value))
            if mapped is None:
                issues.append((key, f"no approved phrase/symbol for {key} = {value!r}"))
                continue
            phrase_key, symbol_key = mapped
            text, status = phrase_text(phrase_key)
            sym = library.symbol(symbol_key)
            slots.append(
                Slot(
                    key,
                    "symbol",
                    text,
                    value,
                    phrase_key=phrase_key,
                    phrase_status=status,
                    symbol_key=symbol_key,
                    schematic=bool(sym and sym.schematic_placeholder),
                    justifications=just,
                )
            )
        elif marker := MARKERS.get(compiled.context.market, {}).get(key):
            sym = library.symbol(marker)
            if sym is None:
                issues.append((key, f"unknown symbol {marker}"))
                continue
            slots.append(
                Slot(
                    key,
                    "symbol",
                    str(value),
                    value,
                    symbol_key=sym.key,
                    schematic=sym.schematic_placeholder,
                    justifications=just,
                )
            )
        elif key == "PACKAGE_CONTENTS" and facts.get("device_name"):
            # ADR-056 (MDR 23.2(b)): "5 × <device name>" reads the same in every language; a bare
            # number would not say what it counts.
            text = f"{value} × {facts['device_name']}"
            slots.append(Slot(key, "text", text, value, justifications=just))
        else:
            slots.append(Slot(key, "text", str(value), value, justifications=just))
    return SlotPlan(tuple(slots), tuple(issues), tuple(missing))
