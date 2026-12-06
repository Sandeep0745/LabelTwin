"""Bidirectional closure: compiled obligations vs an existing label (system_design.md §3.3; FR-22).

Classes, exactly as defined in the frozen answer key (data/oracle_manifests/change_events_v1.yaml):
  UNMET                required key absent from the label
  ORPHAN_REVIEW        label key not required and not a reviewed exception (review, not "illegal")
  VALUE_DRIFT          key on both sides, label value != required value (structural values only)
  JUSTIFICATION_DRIFT  key on both sides, same value, recorded rules != compiled justifications
  UNKNOWN / JUDGMENT_REQUIRED / CONFLICT   carried over from compilation
Artwork-level constraints (e.g. production identifier present in the barcode) are checked by the
verifier on the rendered artifact (Phase 3), not here.
"""

from collections import defaultdict

from labeltwin.compiler.model import (
    JUSTIFICATION_DRIFT,
    ORPHAN_REVIEW,
    UNMET,
    VALUE_DRIFT,
    ClosureReport,
    CompiledSet,
    LabelState,
    values_equal,
)


def closure_diff(compiled: CompiledSet, label: LabelState) -> ClosureReport:
    required, actual = compiled.obligations, label.elements
    issues: dict[str, set[str]] = defaultdict(set)
    issues[UNMET] = set(required) - set(actual)
    issues[ORPHAN_REVIEW] = set(actual) - set(required) - set(label.reviewed_exceptions)
    for key in set(required) & set(actual):
        if not values_equal(actual[key].value, required[key].required_value):
            issues[VALUE_DRIFT].add(key)
        elif actual[key].justified_by != required[key].justifications:
            issues[JUSTIFICATION_DRIFT].add(key)
    for u in compiled.unresolved:
        issues[u.kind.value].add(u.key)
    return ClosureReport.build(issues)
