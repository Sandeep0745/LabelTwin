"""Independent challenge (review fix 5, ADR-024): cases prepared by someone who did not build the
rules, on a second synthetic device family, scored with the SAME comparison code as the frozen
benchmark and reported separately from it.

An intake folder holds four files written by the preparer:
  preparer.yaml  who prepared it and the independence statements
  family.yaml    the second product family (same format and fact vocabulary as cvc-7020.yaml)
  baseline.yaml  what that family's labels carry today, hand-written (ADR-012 format)
  cases.yaml     change cases (answer-key format of change_events_v1.yaml) and artwork cases

`check` validates structure only and never compiles a case, so it cannot leak an answer.
`freeze` records the hash of each file. `run` refuses a folder whose files changed after freezing,
then scores every case. This module only READS expectations; it never writes them (CLAUDE.md §6).
"""

import dataclasses
import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import yaml

from labeltwin.compiler.changes import ChangeError, apply_change, parse_change
from labeltwin.compiler.model import CLOSURE_CLASSES, VariantContext
from labeltwin.compiler.simulate import simulate_change
from labeltwin.domain.catalog import BaselineLabels, ProductFamily
from labeltwin.domain.gs1 import gtin_check_digit
from labeltwin.domain.hashing import sha256_hex
from labeltwin.evaluation import mutations as M
from labeltwin.evaluation.oracle import DELTAS, OracleEvent, _expand, compare
from labeltwin.evaluation.t1_defects import PROD, author
from labeltwin.rules.loader import Dataset, DatasetError, cross_validate
from labeltwin.verification.verify import verify_label

FILES = ("preparer.yaml", "family.yaml", "baseline.yaml", "cases.yaml")
FREEZE = "FROZEN.json"
ON = date(2026, 11, 25)  # same evaluation date as the frozen benchmark (t2_impact.ON)
MIN_NEW_REQUIREMENT_CASES = 3
FAULTS: dict[str, tuple[str, ...]] = {  # fault type -> required parameters
    "NONE": (),
    "WRONG_SYMBOL_IMAGE": ("element", "symbol"),
    "REMOVE_ELEMENT": ("element",),
    "REPLACE_TEXT": ("element", "text"),
    "WRONG_DI": ("gtin",),
    "DROP_PI": (),
    "CORRUPT_GTIN": (),
    "ALTER_HRI": (),
    "DAMAGE_BARCODE": (),
    "PLAIN_DATAMATRIX": (),
}
EXPECTS = ("BLOCKED", "PASSES")


class IntakeError(ValueError):
    """The intake folder is unusable; every message names the file and the field."""


class FrozenChanged(RuntimeError):
    pass


@dataclass(frozen=True)
class Intake:
    root: Path
    preparer: dict[str, Any]
    ds: Dataset
    change_cases: list[dict[str, Any]]
    artwork_cases: list[dict[str, Any]]
    baseline_closure: list[dict[str, Any]]


def _yaml(path: Path) -> Any:
    if not path.is_file():
        raise IntakeError(f"missing file {path.name}")
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise IntakeError(f"{path.name}: not valid YAML: {exc}") from exc


def _gtin_hints(raw: Any) -> str:
    """For each 14-digit GTIN with a wrong check digit, the GTIN with the right one."""
    hints = []
    for sku in (raw or {}).get("skus") or []:
        for pack in sku.get("pack_levels") or []:
            gtin = str(pack.get("gtin", ""))
            if len(gtin) == 14 and gtin.isdigit():
                right = gtin[:13] + str(gtin_check_digit(gtin[:13]))
                if right != gtin:
                    hints.append(f"{sku.get('id')} {pack.get('level')}: {gtin} -> {right}")
    return ("\n  hint, correct check digits: " + "; ".join(hints)) if hints else ""


def load_intake(root: Path, base: Dataset) -> Intake:
    """Build a Dataset from the shared rules, phrases, symbols and templates plus the preparer's
    family and baseline labels."""
    preparer = _yaml(root / "preparer.yaml") or {}
    raw_family = _yaml(root / "family.yaml")
    try:
        family = ProductFamily.model_validate(raw_family)
    except ValueError as exc:
        raise IntakeError(f"family.yaml: {exc}{_gtin_hints(raw_family)}") from exc
    try:
        baseline = BaselineLabels.model_validate(_yaml(root / "baseline.yaml"))
    except ValueError as exc:
        raise IntakeError(f"baseline.yaml: {exc}") from exc
    cases = _yaml(root / "cases.yaml") or {}
    ds = dataclasses.replace(base, family=family, baseline=baseline)
    return Intake(
        root,
        preparer,
        ds,
        list(cases.get("change_cases") or []),
        list(cases.get("artwork_cases") or []),
        list(cases.get("baseline_closure") or []),
    )


def _variant_ids(ds: Dataset) -> set[str]:
    return {VariantContext(**c).variant_id for c in ds.family.variant_contexts()}


def known_elements(ds: Dataset) -> set[str]:
    rule_keys = {o.element_key for r in ds.rules for o in r.obligations}
    label_keys = {e.key for s in ds.baseline.label_sets for e in s.elements}
    return rule_keys | label_keys


def check(intake: Intake, base: Dataset) -> list[str]:
    """Every problem with the intake (empty = usable). Structure only: no case is compiled."""
    p: list[str] = []
    ds, prep = intake.ds, intake.preparer
    for f in ("name", "role", "organisation_or_context", "date"):
        if not prep.get(f):
            p.append(f"preparer.yaml: '{f}' is required")
    for f in ("did_not_build_labeltwin_rules", "did_not_run_labeltwin_before_freezing"):
        if prep.get("statements", {}).get(f) is not True:
            p.append(f"preparer.yaml: statements.{f} must be true")
    if ds.family.product_id == base.family.product_id:
        p.append("family.yaml: must be a second family, not the existing product_id")
    if dict(ds.family.fact_vocabulary) != dict(base.family.fact_vocabulary):
        p.append("family.yaml: fact_vocabulary must be copied unchanged (the rules use it)")
    p += [f"dataset: {x}" for x in cross_validate(ds)]

    vids, elements = _variant_ids(ds), known_elements(ds)
    selects = [b.get("select") for b in intake.baseline_closure] + [
        blk.get("select") for c in intake.change_cases for blk in c.get("expected") or []
    ]
    for sel in selects:
        if not isinstance(sel, dict) or not {"market", "pack_levels"} <= set(sel):
            p.append(f"cases.yaml: select {sel!r} needs market and pack_levels")
        elif not _expand(ds, sel):
            p.append(f"cases.yaml: select {sel!r} matches no variant of this family")

    ids: set[str] = set()
    specs: list[str] = []
    new_req = 0
    for c in intake.change_cases:
        cid = c.get("id", "?")
        if cid in ids:
            p.append(f"cases.yaml: duplicate id {cid}")
        ids.add(cid)
        for f in ("title", "change", "why"):
            if not c.get(f):
                p.append(f"cases.yaml {cid}: '{f}' is required")
        # `expected: []` is a valid "no label is affected" probe (unlisted = not impacted).
        if not isinstance(c.get("expected"), list):
            p.append(f"cases.yaml {cid}: 'expected' is required (use [] if no label is affected)")
        try:
            spec = parse_change(c.get("change"))
            apply_change(ds.family, list(ds.rules), ds.baseline.revision, spec)
            specs.append(json.dumps(spec.model_dump(mode="json"), sort_keys=True))
        except (ValueError, ChangeError) as exc:
            p.append(f"cases.yaml {cid}: change is not valid: {str(exc).splitlines()[0]}")
        for blk in c.get("expected") or []:
            keys = [k for d in DELTAS for k in blk.get(d, [])]
            closure = blk.get("closure_after") or {}
            for cls in closure:
                if cls not in CLOSURE_CLASSES:
                    p.append(f"cases.yaml {cid}: unknown closure class {cls}")
            for k in keys:
                if k not in elements:
                    p.append(f"cases.yaml {cid}: unknown element key {k} (see GLOSSARY.md)")
        if c.get("creates_new_requirement") is True:
            new_req += 1
            if not any(
                blk.get("created") or (blk.get("closure_after") or {}).get("UNMET")
                for blk in c.get("expected") or []
            ):
                p.append(
                    f"cases.yaml {cid}: creates_new_requirement is true but no 'created' "
                    "or UNMET element is expected"
                )
    if new_req < MIN_NEW_REQUIREMENT_CASES:
        p.append(
            f"cases.yaml: need at least {MIN_NEW_REQUIREMENT_CASES} change cases with "
            f"creates_new_requirement: true (found {new_req})"
        )
    new_specs = [
        s
        for s, c in zip(specs, intake.change_cases, strict=False)
        if c.get("creates_new_requirement")
    ]
    if len(set(new_specs)) != len(new_specs):
        p.append("cases.yaml: the new-requirement changes must be distinct changes")

    symbols = {s.key for s in ds.library.symbols}
    wrong_image = 0
    for a in intake.artwork_cases:
        aid = a.get("id", "?")
        if aid in ids:
            p.append(f"cases.yaml: duplicate id {aid}")
        ids.add(aid)
        v = a.get("variant") or {}
        vid = f"{v.get('sku')}:{v.get('pack_level')}:{v.get('market')}-{v.get('language')}"
        if vid not in vids:
            p.append(f"cases.yaml {aid}: variant {vid} does not exist in this family")
        fault = a.get("fault") or {}
        kind = fault.get("type")
        if kind not in FAULTS:
            p.append(f"cases.yaml {aid}: fault.type must be one of {sorted(FAULTS)}")
            continue
        for param in FAULTS[kind]:
            if not fault.get(param):
                p.append(f"cases.yaml {aid}: fault {kind} needs '{param}'")
        if fault.get("symbol") and fault["symbol"] not in symbols:
            p.append(f"cases.yaml {aid}: unknown symbol {fault['symbol']}")
        if fault.get("element") and fault["element"] not in elements:
            p.append(f"cases.yaml {aid}: unknown element key {fault['element']}")
        if a.get("expect") not in EXPECTS:
            p.append(f"cases.yaml {aid}: expect must be BLOCKED or PASSES")
        if not a.get("why"):
            p.append(f"cases.yaml {aid}: 'why' is required")
        wrong_image += kind == "WRONG_SYMBOL_IMAGE"
    if wrong_image < 1:
        p.append("cases.yaml: include at least one WRONG_SYMBOL_IMAGE artwork case")
    return p


# ---- freezing ----


def file_hashes(root: Path) -> dict[str, str]:
    return {f: f"sha256:{sha256_hex((root / f).read_bytes())}" for f in FILES}


def freeze(root: Path) -> dict[str, Any]:
    if (root / FREEZE).exists():
        raise FrozenChanged(f"{FREEZE} already exists: a frozen intake is never re-frozen")
    record = {
        "files": file_hashes(root),
        "frozen_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "statement": "Frozen before LabelTwin was run on any of these cases.",
    }
    (root / FREEZE).write_text(json.dumps(record, indent=2) + "\n", "utf-8", newline="\n")
    return record


def verify_frozen(root: Path) -> dict[str, Any]:
    path = root / FREEZE
    if not path.is_file():
        raise FrozenChanged("not frozen yet: run `freeze` first (and commit the folder)")
    record: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    now = file_hashes(root)
    changed = [f for f in FILES if record["files"].get(f) != now[f]]
    if changed:
        raise FrozenChanged(f"changed after freezing: {changed}")
    return record


# ---- scoring ----


@dataclass
class Result:
    case_id: str
    kind: str  # change | artwork
    title: str
    expected: str
    found: str
    agree: bool
    details: list[str] = field(default_factory=list)
    why: str = ""

    def as_dict(self) -> dict[str, Any]:
        return dict(vars(self))


def _summary(per_variant: Mapping[str, Mapping[str, Any]]) -> str:
    impacted = sorted(v for v, e in per_variant.items() if e["impacted"])
    new = sorted({k for e in per_variant.values() for k in e["new"]})
    return f"{len(impacted)} variants impacted; newly required: {', '.join(new) or 'none'}"


def run_change(intake: Intake, case: dict[str, Any]) -> Result:
    ds = intake.ds
    baseline: dict[str, dict[str, list[str]]] = {}
    for block in intake.baseline_closure:
        for vid in _expand(ds, block["select"]):
            baseline[vid] = block.get("closure") or {}
    expected: dict[str, dict[str, Any]] = {
        vid: {**{d: [] for d in DELTAS}, "closure_after": baseline.get(vid, {}), "listed": False}
        for vid in _variant_ids(ds)
    }
    for block in case["expected"]:
        for vid in _expand(ds, block["select"]):
            expected[vid] = {
                **{d: block.get(d, []) for d in DELTAS},
                "closure_after": block.get("closure_after") or {},
                "listed": True,
            }
    event = OracleEvent(case["id"], "independent", case["title"], case["change"], expected)
    report = simulate_change(ds, parse_change(case["change"]), ON)
    problems = compare(report, event)

    def newly(closure: Mapping[str, Any], before: Mapping[str, Any], created: Any) -> set[str]:
        return set(created) | (set(closure.get("UNMET", [])) - set(before.get("UNMET", [])))

    exp_view = {
        vid: {
            "impacted": e["listed"],
            "new": newly(e["closure_after"], baseline.get(vid, {}), e["created"]),
        }
        for vid, e in expected.items()
    }
    got_view = {
        v.context.variant_id: {
            "impacted": v.impacted,
            "new": newly(v.closure_after.issues, v.closure_before.issues, v.created),
        }
        for v in report.variants
    }
    return Result(
        case["id"],
        "change",
        case["title"],
        _summary(exp_view),
        _summary(got_view),
        not problems,
        problems,
        case.get("why", ""),
    )


def run_artwork(intake: Intake, case: dict[str, Any]) -> Result:
    ds = intake.ds
    v = case["variant"]
    ctx = VariantContext(v["sku"], v["pack_level"], v["market"], v["language"])
    a = author(ds, ds.family, ctx, ds.library)
    pdf, layout = a.label.pdf, a.label.layout
    hri = next(s.text for s in a.plan.slots if s.kind == "barcode")
    f = case["fault"]
    kind = f["type"]
    detail = ""
    try:
        if kind == "WRONG_SYMBOL_IMAGE":
            pdf = M.wrong_symbol_image(pdf, layout, f["element"], f["symbol"])
        elif kind == "REMOVE_ELEMENT":
            pdf = M.remove_element(pdf, layout, f["element"])
        elif kind == "REPLACE_TEXT":
            pdf = M.replace_text(pdf, layout, f["element"], f["text"])
        elif kind == "WRONG_DI":
            pdf = M.wrong_di(pdf, layout, hri, f["gtin"])
        elif kind == "DROP_PI":
            pdf = M.drop_pi(pdf, layout, hri)
        elif kind == "CORRUPT_GTIN":
            pdf = M.corrupt_gtin(pdf, layout, hri)
        elif kind == "ALTER_HRI":
            pdf = M.alter_hri(pdf, layout, hri)
        elif kind == "DAMAGE_BARCODE":
            pdf = M.damage_barcode(pdf, layout)
        elif kind == "PLAIN_DATAMATRIX":
            pdf = M.plain_datamatrix(pdf, layout, hri)
    except (StopIteration, ValueError, KeyError) as exc:
        detail = f"fault could not be applied to this label: {exc!r}"
    report = verify_label(
        pdf,
        a.plan,
        layout,
        a.compiled,
        a.facts,
        PROD,
        None,
        known_symbols=[s.key for s in ds.library.symbols],
    )
    blocking = sorted({x.check_id for x in report.blocking()})
    found = "BLOCKED" if blocking else "PASSES"
    details = ([detail] if detail else []) + (
        [f"blocking checks: {', '.join(blocking)}"] if blocking else []
    )
    return Result(
        case["id"],
        "artwork",
        f"{kind} on {ctx.variant_id}",
        case["expect"],
        found,
        found == case["expect"] and not detail,
        details,
        case.get("why", ""),
    )


def run_all(intake: Intake) -> list[Result]:
    return [run_change(intake, c) for c in intake.change_cases] + [
        run_artwork(intake, a) for a in intake.artwork_cases
    ]


def load_checked(root: Path, base: Dataset) -> Intake:
    intake = load_intake(root, base)
    problems = check(intake, base)
    if problems:
        raise IntakeError("intake has problems:\n  - " + "\n  - ".join(problems))
    return intake


__all__ = [
    "FAULTS",
    "DatasetError",
    "FrozenChanged",
    "Intake",
    "IntakeError",
    "Result",
    "check",
    "freeze",
    "load_checked",
    "load_intake",
    "run_all",
    "verify_frozen",
]
