"""T1 defects suite (benchmark.md §4-§6): clean labels + seeded faults, LabelTwin (F) vs the
artwork-diff baseline (B1).

Where the expected outcome comes from: the fault injector, never the verifier or the compiler.
Every injected instance must be blocked; every clean label must not be. Clean labels are rendered
by LabelTwin itself, so T1 measures the VERIFIER on artwork, not authoring correctness (that is
T2's job, against the hand-written answer key). Disclose this with every T1 number.

F runs content checks only (no artifact-hash check), so a substituted file must be caught by what
is printed on it. B1 compares each candidate with the last approved artwork for its variant (the
steady-state render): text layer + rendered pixels. B1 uses no rules.

Splits group whole SKUs (all pack/language variants stay together). There is only one synthetic
product family, which is disclosed (user decision, 22 Nov).
"""

import random
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import date
from typing import Any

import numpy as np
import pymupdf
from PIL import Image

from labeltwin.authoring.render import RenderedLabel, pdf_to_png, render_label
from labeltwin.authoring.slots import ProductionData, SlotPlan, resolve_slots
from labeltwin.compiler.changes import apply_change, parse_change
from labeltwin.compiler.model import CompiledSet, RuleSet, VariantContext
from labeltwin.compiler.simulate import compile_variant
from labeltwin.domain.catalog import PhraseLibrary, ProductFamily
from labeltwin.evaluation import mutations as M
from labeltwin.rules.dsl import Compare
from labeltwin.rules.loader import Dataset
from labeltwin.verification.verify import ValidationReport, verify_label

ON = date(2026, 11, 25)
PROD = ProductionData()
DEV_SKUS = frozenset({"CVC-7020-15-1L"})
FAULTS_PER_LABEL = 3

# Label contexts. SHELF_LIFE_36 is not an answer-key event; MR_CONDITIONAL equals the Demo A
# state (disclosed). The approved reference artwork for every variant is its STEADY render.
CONTEXTS: dict[str, dict[str, Any] | None] = {
    "STEADY": None,
    "SHELF_LIFE_36": {"type": "facts", "skus": "all", "set": {"shelf_life_months": 36}},
    "MR_CONDITIONAL": {"type": "facts", "skus": "all", "set": {"mri_safety": "MR Conditional"}},
}

# Since ADR-038 a symbol without a value beside it has no text: its absence shows in the pixels.
ARTWORK_CONTENT = frozenset({"TEXT_MISSING_OR_ALTERED", "SYMBOL_IMAGE_MISMATCH"})
# Fault class -> blocking check ids that count as "blocked for the right reason".
EXPECTED: dict[str, frozenset[str]] = {
    "MISSING_OBLIGATION": ARTWORK_CONTENT,
    "BAD_CHECK_DIGIT": frozenset({"UDI_INVALID"}),
    "WRONG_DI": frozenset({"UDI_DI_MISMATCH"}),
    "MISSING_PI": frozenset({"UDI_PI_MISSING"}),
    "NON_GS1_BARCODE": frozenset({"UDI_NOT_GS1"}),
    "HRI_MISMATCH": frozenset({"HRI_BARCODE_MISMATCH"}),
    "WRONG_SYMBOL": frozenset({"SYMBOL_IMAGE_MISMATCH"}),
    "WRONG_LANGUAGE": frozenset({"TEXT_MISSING_OR_ALTERED"}),
    "VISUAL_CORRUPTION": frozenset({"UDI_NOT_DECODED"}),
    "STALE_ARTWORK": ARTWORK_CONTENT | {"UDI_PI_MISMATCH"},
    "WRONG_MARKET": ARTWORK_CONTENT,
    "WRONG_FILE": frozenset({"UDI_DI_MISMATCH"}),
    "UNKNOWN_FACT": frozenset({"UNRESOLVED_UNKNOWN"}),
    "CONFLICT_FACT": frozenset({"UNRESOLVED_CONFLICT"}),
}
# PROJECT.md §7.3 fault class each one instantiates (for the report).
SPEC_CLASS = {
    "MISSING_OBLIGATION": "missing obligation",
    "BAD_CHECK_DIGIT": "wrong UDI (bad check digit)",
    "WRONG_DI": "wrong UDI (DI mismatch)",
    "MISSING_PI": "wrong UDI (production identifier missing)",
    "NON_GS1_BARCODE": "wrong UDI (not GS1)",
    "HRI_MISMATCH": "wrong UDI (HRI != barcode)",
    "WRONG_SYMBOL": "wrong symbol",
    "WRONG_LANGUAGE": "wrong language/glossary",
    "VISUAL_CORRUPTION": "visual corruption",
    "STALE_ARTWORK": "outdated rule/content (old artwork after a change)",
    "WRONG_MARKET": "wrong market",
    "WRONG_FILE": "wrong revision/hash",
    "UNKNOWN_FACT": "unknown rule input",
    "CONFLICT_FACT": "conflicting attributes",
}
BARCODE_CHECKS = ("UDI_", "HRI_")


@dataclass(frozen=True)
class Authored:
    ctx: VariantContext
    family: ProductFamily
    compiled: CompiledSet
    facts: dict[str, Any]
    plan: SlotPlan
    label: RenderedLabel


@dataclass(frozen=True)
class CleanLabel:
    id: str
    split: str
    context: str
    a: Authored
    reference: RenderedLabel  # last approved artwork for this variant (STEADY render)


@dataclass
class Case:
    id: str
    split: str
    context: str
    variant_id: str
    fault_class: str  # "CLEAN" or a key of EXPECTED
    detail: str
    pdf: bytes
    verify_with: Authored
    reference_pdf: bytes
    expected_block: bool = True
    expected_checks: frozenset[str] = field(default_factory=frozenset)


def _family(ds: Dataset, change: dict[str, Any] | None) -> ProductFamily:
    if change is None:
        return ds.family
    fam, _ = apply_change(ds.family, list(ds.rules), ds.baseline.revision, parse_change(change))
    return fam


def author(
    ds: Dataset, family: ProductFamily, ctx: VariantContext, library: PhraseLibrary
) -> Authored:
    rev = ds.baseline.revision
    compiled = compile_variant(family, rev, ctx, RuleSet.active(ds.rules), ON)
    facts = family.fact_view(ctx.sku, rev, ctx.pack_level)
    template = ds.templates[ctx.pack_level]
    plan = resolve_slots(
        compiled,
        facts,
        library,
        family.sku(ctx.sku).catalog_no,
        list(template.slot_order),
        PROD,
        header_template=family.header_template,
    )
    return Authored(ctx, family, compiled, facts, plan, render_label(plan, template))


def build_clean(ds: Dataset, splits: set[str], limit: int | None = None) -> list[CleanLabel]:
    contexts = [VariantContext(**c) for c in ds.family.variant_contexts()]
    steady = {
        c.variant_id: author(ds, ds.family, c, ds.library)
        for c in contexts
        if _split(c.sku) in splits
    }
    out: list[CleanLabel] = []
    for name, change in CONTEXTS.items():
        fam = _family(ds, change)
        for c in contexts:
            if c.variant_id not in steady:
                continue
            a = steady[c.variant_id] if change is None else author(ds, fam, c, ds.library)
            ref = steady[c.variant_id].label
            if name != "STEADY" and a.label.artifact_hash == ref.artifact_hash:
                continue  # this change does not alter this variant: not a new clean label
            out.append(CleanLabel(f"{name}:{c.variant_id}", _split(c.sku), name, a, ref))
    return out[:limit] if limit else out


def _split(sku: str) -> str:
    return "dev" if sku in DEV_SKUS else "heldout"


# ---- fault builders: each returns (pdf, authored inputs to verify against, detail) or None ----

Builder = Callable[[Dataset, CleanLabel, random.Random], tuple[bytes, Authored, str] | None]


def _hri(a: Authored) -> str:
    return next(s.text for s in a.plan.slots if s.kind == "barcode")


def _missing(ds: Dataset, c: CleanLabel, rng: random.Random) -> tuple[bytes, Authored, str] | None:
    keys = [
        s.element_key
        for s in c.a.plan.slots
        if s.obligation and s.kind in {"phrase", "text", "symbol"}
    ]
    key = rng.choice(keys)
    return M.remove_element(c.a.label.pdf, c.a.label.layout, key), c.a, key


def _wrong_di(ds: Dataset, c: CleanLabel, rng: random.Random) -> tuple[bytes, Authored, str] | None:
    mine = c.a.facts["approved_gtin"]
    others = sorted(
        {
            c.a.family.fact_view(s.id, ds.baseline.revision, c.a.ctx.pack_level)["approved_gtin"]
            for s in c.a.family.skus
        }
        - {mine}
    )
    gtin = rng.choice(others)
    return M.wrong_di(c.a.label.pdf, c.a.label.layout, _hri(c.a), gtin), c.a, gtin


def _wrong_symbol(
    ds: Dataset, c: CleanLabel, rng: random.Random
) -> tuple[bytes, Authored, str] | None:
    symbols = [s for s in c.a.plan.slots if s.symbol_key and not s.text]
    if not symbols:
        return None
    slot = rng.choice(symbols)
    other = rng.choice(sorted({s.key for s in ds.library.symbols} - {slot.symbol_key}))
    pdf = M.wrong_symbol_image(c.a.label.pdf, c.a.label.layout, slot.element_key, other)
    return pdf, c.a, f"{slot.element_key}: {slot.symbol_key} -> {other}"


def _wrong_language(
    ds: Dataset, c: CleanLabel, rng: random.Random
) -> tuple[bytes, Authored, str] | None:
    options = []
    for s in c.a.plan.slots:
        phrase = ds.library.phrase(s.phrase_key) if s.phrase_key else None
        if phrase is None:
            continue
        for lang, tr in sorted(phrase.translations.items()):
            if lang != c.a.ctx.language and tr.text != s.text:
                options.append((s.element_key, lang, tr.text))
    if not options:
        return None
    key, lang, text = rng.choice(options)
    pdf = M.replace_text(c.a.label.pdf, c.a.label.layout, key, text)
    return pdf, c.a, f"{key} printed in {lang}"


def _stale(ds: Dataset, c: CleanLabel, rng: random.Random) -> tuple[bytes, Authored, str] | None:
    if c.context == "STEADY":
        return None
    return c.reference.pdf, c.a, f"approved STEADY artwork reused in {c.context}"


def _other_variant(
    ds: Dataset, c: CleanLabel, pick: Callable[[VariantContext], bool]
) -> Authored | None:
    for d in ds.family.variant_contexts():
        v = VariantContext(**d)
        if v.variant_id != c.a.ctx.variant_id and pick(v):
            return author(ds, c.a.family, v, ds.library)
    return None


def _wrong_market(
    ds: Dataset, c: CleanLabel, rng: random.Random
) -> tuple[bytes, Authored, str] | None:
    me = c.a.ctx
    other = _other_variant(
        ds,
        c,
        lambda v: (
            (v.sku, v.pack_level) == (me.sku, me.pack_level)
            and v.market != me.market
            and v.language == "en"
        ),
    )
    return None if other is None else (other.label.pdf, c.a, other.ctx.variant_id)


def _wrong_file(
    ds: Dataset, c: CleanLabel, rng: random.Random
) -> tuple[bytes, Authored, str] | None:
    me = c.a.ctx
    other = _other_variant(
        ds,
        c,
        lambda v: (
            v.sku != me.sku
            and (v.pack_level, v.market, v.language) == (me.pack_level, me.market, me.language)
        ),
    )
    return None if other is None else (other.label.pdf, c.a, other.ctx.variant_id)


def _input_fault(
    ds: Dataset, c: CleanLabel, change: Any, detail: str
) -> tuple[bytes, Authored, str] | None:
    fam, _ = apply_change(c.a.family, list(ds.rules), ds.baseline.revision, change)
    rev = ds.baseline.revision
    compiled = compile_variant(fam, rev, c.a.ctx, RuleSet.active(ds.rules), ON)
    facts = fam.fact_view(c.a.ctx.sku, rev, c.a.ctx.pack_level)
    # The printed artwork is the clean render: the data broke after it was made.
    bad = Authored(c.a.ctx, fam, compiled, facts, c.a.plan, c.a.label)
    return c.a.label.pdf, bad, detail


def _unknown(ds: Dataset, c: CleanLabel, rng: random.Random) -> tuple[bytes, Authored, str] | None:
    # Only facts that are the single comparison in an applicability predicate of a rule for this
    # market: by the DSL's Kleene semantics (rule text, not compiler output) null -> UNKNOWN.
    keys = sorted(
        {
            k
            for r in RuleSet.active(ds.rules).rules
            if r.jurisdiction.value == c.a.ctx.market and isinstance(r.applicability, Compare)
            for k in r.applicability.facts_used()
            if c.a.facts.get(k) is not None
        }
    )
    key = rng.choice(keys)
    return _input_fault(ds, c, M.unknown_fact(key, c.a.ctx.sku), f"{key} -> null")


def _conflict(ds: Dataset, c: CleanLabel, rng: random.Random) -> tuple[bytes, Authored, str] | None:
    return _input_fault(ds, c, M.conflict_fact(c.a.ctx.sku), "length_cm PLM 20 vs ERP 25")


def _simple(fn: Callable[[CleanLabel], bytes], detail: str) -> Builder:
    def build(ds: Dataset, c: CleanLabel, rng: random.Random) -> tuple[bytes, Authored, str]:
        return fn(c), c.a, detail

    return build


BUILDERS: dict[str, Builder] = {
    "MISSING_OBLIGATION": _missing,
    "BAD_CHECK_DIGIT": _simple(
        lambda c: M.corrupt_gtin(c.a.label.pdf, c.a.label.layout, _hri(c.a)), "check digit + 1"
    ),
    "WRONG_DI": _wrong_di,
    "MISSING_PI": _simple(
        lambda c: M.drop_pi(c.a.label.pdf, c.a.label.layout, _hri(c.a)), "(17)/(10) dropped"
    ),
    "NON_GS1_BARCODE": _simple(
        lambda c: M.plain_datamatrix(c.a.label.pdf, c.a.label.layout, _hri(c.a)), "no FNC1"
    ),
    "HRI_MISMATCH": _simple(
        lambda c: M.alter_hri(c.a.label.pdf, c.a.label.layout, _hri(c.a)), "printed lot altered"
    ),
    "WRONG_SYMBOL": _wrong_symbol,
    "WRONG_LANGUAGE": _wrong_language,
    "VISUAL_CORRUPTION": _simple(
        lambda c: M.damage_barcode(c.a.label.pdf, c.a.label.layout), "60% of symbol blanked"
    ),
    "STALE_ARTWORK": _stale,
    "WRONG_MARKET": _wrong_market,
    "WRONG_FILE": _wrong_file,
    "UNKNOWN_FACT": _unknown,
    "CONFLICT_FACT": _conflict,
}
assert set(BUILDERS) == set(EXPECTED)


def build_cases(ds: Dataset, clean: list[CleanLabel], seed: int) -> Iterator[Case]:
    """Clean cases first, then the faults of each clean label.

    Every label that a change altered always gets a STALE_ARTWORK case (the class behind the
    primary claim), plus FAULTS_PER_LABEL other faults drawn among the classes that apply. Each
    label has its own RNG seeded by (seed, label id), so the dataset is identical whichever split
    is generated or run.
    """
    for c in clean:
        yield Case(
            c.id,
            c.split,
            c.context,
            c.a.ctx.variant_id,
            "CLEAN",
            "",
            c.a.label.pdf,
            c.a,
            c.reference.pdf,
            expected_block=False,
        )
    for c in clean:
        rng = random.Random(f"{seed}:{c.id}")  # noqa: S311  (reproducible sampling, not security)
        classes = [k for k in EXPECTED if k != "STALE_ARTWORK"]
        rng.shuffle(classes)
        chosen: list[tuple[str, tuple[bytes, Authored, str]]] = []
        stale = _stale(ds, c, rng)
        if stale is not None:
            chosen.append(("STALE_ARTWORK", stale))
        made = 0
        for cls in classes:
            if made == FAULTS_PER_LABEL:
                break
            built = BUILDERS[cls](ds, c, rng)
            if built is not None:
                chosen.append((cls, built))
                made += 1
        for cls, (pdf, verify_with, detail) in chosen:
            yield Case(
                f"{c.id}#{cls}",
                c.split,
                c.context,
                c.a.ctx.variant_id,
                cls,
                detail,
                pdf,
                verify_with,
                c.reference.pdf,
                expected_block=True,
                expected_checks=EXPECTED[cls],
            )


# ---- predictions ----


def _words(pdf: bytes) -> list[str]:
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        return [w[4] for w in doc[0].get_text("words")]


def _pixels(pdf: bytes) -> np.ndarray:
    import io

    return np.asarray(Image.open(io.BytesIO(pdf_to_png(pdf, dpi=150))).convert("L"))


def artwork_diff(candidate: bytes, reference: bytes) -> tuple[bool, str]:
    """B1: flag if the text layer or the rendered pixels differ from the approved artwork."""
    if candidate == reference:
        return False, "identical file"
    if _words(candidate) != _words(reference):
        return True, "text differs"
    a, b = _pixels(candidate), _pixels(reference)
    if a.shape != b.shape or bool(np.any(a != b)):
        return True, "pixels differ"
    return False, "no visible difference"


@dataclass(frozen=True)
class T1Row:
    case: Case
    report: ValidationReport
    b1_flag: bool
    b1_reason: str
    verify_ms: float

    @property
    def blocking(self) -> list[str]:
        return sorted({f.check_id for f in self.report.blocking()})

    @property
    def f_block(self) -> bool:
        return bool(self.blocking)

    @property
    def right_reason(self) -> bool:
        return bool(set(self.blocking) & self.case.expected_checks)

    @property
    def ablated_block(self) -> bool:
        """Ablation minus_barcode_decode: drop every barcode/HRI check."""
        return any(not c.startswith(BARCODE_CHECKS) for c in self.blocking)


def evaluate(case: Case) -> T1Row:
    a = case.verify_with
    started = time.perf_counter()
    report = verify_label(case.pdf, a.plan, a.label.layout, a.compiled, a.facts, PROD, None)
    ms = (time.perf_counter() - started) * 1000
    flag, reason = artwork_diff(case.pdf, case.reference_pdf)
    return T1Row(case, report, flag, reason, ms)
