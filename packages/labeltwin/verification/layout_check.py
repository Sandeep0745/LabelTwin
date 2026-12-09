"""Fixed checks on a suggested label layout (FR-67, ADR-039).

A suggestion, from a model or from the fixed search, is only a proposal. It is accepted only if
1. it is a valid LayoutSpec that places every planned element exactly once, keeps together the
   elements that belong together, emphasises only elements on the label and moves to the bottom
   only the last elements of a column (never one of a pair without the other),
2. it fits at the approved minimum font size (the renderer blocks, it never shrinks further),
3. the measured boxes stay inside the margins, do not overlap and leave the barcode clear, and the
   text is not smaller than on the standard layout, and
4. `verify_label`, the same verifier every label goes through, finds nothing on the rendered file
   that it does not also find on the standard layout (an unapproved phrase is a finding on both).
No model takes part in these checks.
"""

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from itertools import combinations, pairwise
from typing import Any

from pydantic import ValidationError

from labeltwin.authoring.layout_spec import (
    BARCODE_PLACES,
    COLUMN_PERCENTS,
    HEADER_KEY,
    LayoutSpec,
)
from labeltwin.authoring.render import (
    FOOTER_H,
    MM,
    Layout,
    LayoutBlocked,
    RenderedLabel,
    layout_label,
    render_label,
)
from labeltwin.authoring.slots import ProductionData, SlotPlan
from labeltwin.compiler.model import CompiledSet
from labeltwin.domain.catalog import LabelTemplate
from labeltwin.verification.verify import ValidationReport, verify_label

# The second element must come directly after the first, in the same column. Only the CE pair
# follows a legal text (MDR Annex I 23.2(l)); the others are this project's own design rules.
KEEP_TOGETHER: tuple[tuple[str, str], ...] = (
    ("MANUFACTURER_NAME", "MANUFACTURER_ADDRESS"),
    ("AUTHORISED_REP_NAME", "AUTHORISED_REP_ADDRESS"),
    ("CE_MARK", "CE_NOTIFIED_BODY_ID"),
    ("MR_CONDITIONAL_SYMBOL", "MR_CONDITIONS_STATEMENT"),
)
MIN_BARCODE_CLEAR = 1.0 * MM  # outside the quiet zone, which is part of the barcode picture
EPS = 0.05  # pt


@dataclass(frozen=True)
class Problem:
    code: str
    detail: str

    def as_dict(self) -> dict[str, str]:
        return {"code": self.code, "detail": self.detail}


def movable_keys(plan: SlotPlan) -> list[str]:
    """The elements a layout may place: all except the header and the barcode."""
    return [
        s.element_key for s in plan.slots if s.kind != "barcode" and s.element_key != HEADER_KEY
    ]


def spec_problems(spec: LayoutSpec, plan: SlotPlan) -> list[Problem]:
    wanted, got = movable_keys(plan), Counter(spec.keys())
    out = [
        Problem("MISSING_ELEMENT", f"{k} is on this label but not in the layout")
        for k in wanted
        if k not in got
    ]
    out += [
        Problem("UNKNOWN_ELEMENT", f"{k} is not an element this layout can place")
        for k in sorted(set(got) - set(wanted))
    ]
    out += [
        Problem("DUPLICATE_ELEMENT", f"{k} is placed {n} times") for k, n in got.items() if n > 1
    ]
    out += [
        Problem("UNKNOWN_EMPHASIS", f"{k} is emphasised but is not placed in the layout")
        for k in spec.emphasis
        if k not in got
    ]
    out += [
        Problem("UNKNOWN_BOTTOM", f"{k} is put at the bottom but is not placed in the layout")
        for k in spec.bottom
        if k not in got
    ]
    for no, column in enumerate(spec.columns, 1):
        tail = [k for k in column if k in spec.bottom]
        if tail and list(column[len(column) - len(tail) :]) != tail:
            out.append(
                Problem(
                    "BOTTOM_NOT_LAST",
                    f"in column {no}, the elements put at the bottom must be its last ones",
                )
            )
    out += [
        Problem("SEPARATED_PAIR", f"{a} and {b} must both be at the bottom, or neither")
        for a, b in KEEP_TOGETHER
        if (a in spec.bottom) != (b in spec.bottom) and a in got and b in got
    ]
    neighbours = {pair for column in spec.columns for pair in pairwise(column)}
    out += [
        Problem("SEPARATED_PAIR", f"{b} must come directly after {a} in the same column")
        for a, b in KEEP_TOGETHER
        if a in wanted and b in wanted and (a, b) not in neighbours
    ]
    return out


def geometry_problems(layout: Layout, template: LabelTemplate) -> list[Problem]:
    """Measured from the finished boxes, not from how they were placed."""
    m = template.margin_mm * MM
    boxes = {p.element_key: p.bbox for p in layout.placed}
    if layout.barcode_bbox is not None:
        boxes["barcode picture"] = layout.barcode_bbox
    out = [
        Problem("OUTSIDE_MARGIN", f"{k} leaves the printable area")
        for k, (x0, top, x1, bottom) in boxes.items()
        if x0 < m - EPS
        or top < m - EPS
        or x1 > layout.width - m + EPS
        or bottom > layout.height - m + EPS
    ]
    for (ka, a), (kb, b) in combinations(boxes.items(), 2):
        clear = MIN_BARCODE_CLEAR if "barcode picture" in (ka, kb) else 0.0
        if (
            a[0] < b[2] + clear - EPS
            and b[0] < a[2] + clear - EPS
            and a[1] < b[3] + clear - EPS
            and b[1] < a[3] + clear - EPS
        ):
            code = "BARCODE_NOT_CLEAR" if clear else "OVERLAP"
            out.append(Problem(code, f"{ka} and {kb} are too close or overlap"))
    return out


def measurements(layout: Layout, template: LabelTemplate) -> dict[str, float]:
    """Simple numbers for comparing layouts; a person still decides which one is better."""
    bottoms = [p.bbox[3] for p in layout.placed]
    if layout.barcode_bbox is not None:
        bottoms.append(layout.barcode_bbox[3])
    return {
        "font_pt": layout.font_size,
        "min_font_pt": template.min_font_pt,
        "free_height_mm": round((layout.height - template.margin_mm * MM - max(bottoms)) / MM, 1),
        "lines_of_text": float(sum(len(p.lines) for p in layout.placed)),
    }


def positions(spec: LayoutSpec, layout: Layout, template: LabelTemplate) -> str:
    """Where each column ends, in words: shows a model which part of its layout is too high."""
    bottoms = {p.element_key: p.bbox[3] for p in layout.placed}
    words = [
        f"column {no} ends at {max(bottoms[k] for k in keys) / MM:.0f} mm"
        for no, keys in enumerate(spec.columns, 1)
        if keys
    ]
    if layout.barcode_bbox is not None:
        top, bottom = layout.barcode_bbox[1] / MM, layout.barcode_bbox[3] / MM
        words.append(f"barcode from {top:.0f} to {bottom:.0f} mm")
    end = template.height_mm - template.margin_mm - FOOTER_H / MM
    return f"at {layout.font_size:g} pt: {', '.join(words)}, everything must end above {end:.0f} mm"


@dataclass(frozen=True)
class Checked:
    """One layout after every check. `rendered` is kept for a layout that could be drawn."""

    spec: LayoutSpec | None  # None: the standard layout
    problems: tuple[Problem, ...]
    rendered: RenderedLabel | None
    report: ValidationReport | None

    @property
    def accepted(self) -> bool:
        return not self.problems and self.rendered is not None


@dataclass(frozen=True)
class LayoutChecker:
    plan: SlotPlan
    template: LabelTemplate
    compiled: CompiledSet
    facts: Mapping[str, Any]
    production: ProductionData
    known_symbols: tuple[str, ...] = ()

    def _verify(self, rendered: RenderedLabel) -> ValidationReport:
        return verify_label(
            rendered.pdf,
            self.plan,
            rendered.layout,
            self.compiled,
            self.facts,
            self.production,
            known_symbols=self.known_symbols,
        )

    def standard(self) -> Checked:
        try:
            rendered = render_label(self.plan, self.template)
        except LayoutBlocked as exc:
            return Checked(None, (Problem("DOES_NOT_FIT", str(exc)),), None, None)
        return Checked(None, (), rendered, self._verify(rendered))

    def check(self, spec: LayoutSpec, standard: Checked) -> Checked:
        problems = spec_problems(spec, self.plan)
        if problems:
            return Checked(spec, tuple(problems), None, None)
        try:
            rendered = render_label(self.plan, self.template, spec=spec)
        except LayoutBlocked as exc:
            why = f"{exc}; {exc.__cause__}" if exc.__cause__ else str(exc)
            return Checked(spec, (Problem("DOES_NOT_FIT", why),), None, None)
        problems = geometry_problems(rendered.layout, self.template)
        if standard.rendered is not None:
            size, usual = rendered.layout.font_size, standard.rendered.layout.font_size
            if size < usual:
                problems.append(
                    Problem(
                        "SMALLER_TEXT",
                        f"text would be {size:g} pt; the standard layout prints it at {usual:g} pt",
                    )
                )
        report = self._verify(rendered)
        problems += [
            Problem("VERIFIER_FINDING", f"{check}{f' on {key}' if key else ''}")
            for check, key in sorted(
                _serious(report) - (_serious(standard.report) if standard.report else set()),
                key=str,
            )
        ]
        return Checked(spec, tuple(problems), rendered, report)

    def fitting(self, spec: LayoutSpec, standard: Checked) -> list[tuple[LayoutSpec, float]]:
        """The same columns with every other width and barcode place: those that fit, with their
        text size. Space only; a chosen one still goes through `check`."""
        usual = standard.rendered.layout.font_size if standard.rendered else 0.0
        out = []
        for percent in COLUMN_PERCENTS if len(spec.columns) == 2 else (None,):
            for place in BARCODE_PLACES:
                try:
                    other = LayoutSpec.model_validate(
                        {**spec.model_dump(), "first_column_percent": percent, "barcode": place}
                    )
                    layout = layout_label(self.plan, self.template, spec=other)
                except (ValidationError, LayoutBlocked):  # not a layout, or too high
                    continue
                if layout.font_size >= usual and not geometry_problems(layout, self.template):
                    out.append((other, layout.font_size))
        return out


def _serious(report: ValidationReport) -> set[tuple[str, str | None]]:
    return {(f.check_id, f.element_key) for f in report.findings if f.severity != "info"}


def _cuts(keys: list[str]) -> Iterable[int]:
    joined = {b for _, b in KEEP_TOGETHER}
    return (i for i in range(1, len(keys)) if keys[i] not in joined)


def search(plan: SlotPlan, template: LabelTemplate) -> LayoutSpec | None:
    """Fixed search, no AI: keep the approved element order, try every allowed column break, width
    and barcode place, and return the one with the largest text, then the most free height, then
    the simplest. Works with AI off (FR-60)."""
    keys = movable_keys(plan)
    if not keys:
        return None
    # One column with the barcode at the bottom left is the standard layout.
    specs = [LayoutSpec(columns=(tuple(keys),), barcode="bottom_right")]
    specs += [
        LayoutSpec(
            columns=(tuple(keys[:i]), tuple(keys[i:])), first_column_percent=percent, barcode=place
        )
        for i in _cuts(keys)
        for percent in COLUMN_PERCENTS
        for place in BARCODE_PLACES
    ]
    best: tuple[tuple[float, float], LayoutSpec] | None = None
    for spec in specs:
        try:
            layout = layout_label(plan, template, spec=spec)
        except LayoutBlocked:
            continue
        if spec_problems(spec, plan) or geometry_problems(layout, template):
            continue
        score = (layout.font_size, measurements(layout, template)["free_height_mm"])
        if best is None or score > best[0]:
            best = (score, spec)
    return best[1] if best else None
