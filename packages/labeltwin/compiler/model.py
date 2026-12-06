"""Compiler data types (system_design.md §2). Plain frozen dataclasses: cheap, hashable, pure."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum
from typing import Any

from labeltwin.domain.hashing import canonical_json, content_hash
from labeltwin.domain.values import ValueRef
from labeltwin.rules.schema import Rule

# Closure classes, in display order (requirement.md FR-22).
UNMET = "UNMET"
ORPHAN_REVIEW = "ORPHAN_REVIEW"
VALUE_DRIFT = "VALUE_DRIFT"
JUSTIFICATION_DRIFT = "JUSTIFICATION_DRIFT"
UNKNOWN = "UNKNOWN"
JUDGMENT_REQUIRED = "JUDGMENT_REQUIRED"
CONFLICT = "CONFLICT"
CLOSURE_CLASSES = (
    UNMET,
    ORPHAN_REVIEW,
    VALUE_DRIFT,
    JUSTIFICATION_DRIFT,
    UNKNOWN,
    JUDGMENT_REQUIRED,
    CONFLICT,
)


class UnresolvedKind(StrEnum):
    UNKNOWN = UNKNOWN  # keyed by rule key: applicability or a required value is unknown
    JUDGMENT_REQUIRED = JUDGMENT_REQUIRED  # keyed by element key: obligation needs a human
    CONFLICT = CONFLICT  # keyed by fact key (sources disagree) or element key (rules disagree)


@dataclass(frozen=True)
class VariantContext:
    sku: str
    pack_level: str
    market: str
    language: str

    @property
    def variant_id(self) -> str:
        return f"{self.sku}:{self.pack_level}:{self.market}-{self.language}"

    def as_dict(self) -> dict[str, str]:
        return {
            "sku": self.sku,
            "pack_level": self.pack_level,
            "market": self.market,
            "language": self.language,
        }


@dataclass(frozen=True)
class Obligation:
    element_key: str
    element_type: str
    required_value: Any
    value_source: str
    constraint: str | None
    severity: str
    judgment_required: bool
    justifications: frozenset[str]  # rule keys, e.g. {"US-UDI-LABEL@1.0"}
    cited: tuple[tuple[str, str], ...]  # (rule key, citation) pairs, sorted by rule key
    fact_keys: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "element_key": self.element_key,
            "element_type": self.element_type,
            "required_value": self.required_value,
            "value_source": self.value_source,
            "constraint": self.constraint,
            "severity": self.severity,
            "judgment_required": self.judgment_required,
            "justifications": sorted(self.justifications),
            "citations": [{"rule": r, "citation": c} for r, c in self.cited],
            "fact_keys": list(self.fact_keys),
        }


@dataclass(frozen=True)
class Unresolved:
    kind: UnresolvedKind
    key: str
    detail: str


@dataclass(frozen=True)
class CompiledSet:
    context: VariantContext
    obligations: Mapping[str, Obligation]
    unresolved: tuple[Unresolved, ...]
    ruleset_hash: str
    facts_hash: str

    @property
    def content_hash(self) -> str:
        return content_hash(
            {
                "context": self.context.as_dict(),
                "obligations": [o.as_dict() for _, o in sorted(self.obligations.items())],
                "unresolved": sorted([u.kind.value, u.key, u.detail] for u in self.unresolved),
                "ruleset_hash": self.ruleset_hash,
                "facts_hash": self.facts_hash,
            }
        )


@dataclass(frozen=True)
class LabelElement:
    """One element of an existing label (the 'actual' side of closure)."""

    key: str
    element_type: str
    value: Any
    justified_by: frozenset[str] = frozenset()
    linked_facts: frozenset[str] = frozenset()  # only the where-used baseline may read these


@dataclass(frozen=True)
class LabelState:
    variant: VariantContext
    revision: str
    elements: Mapping[str, LabelElement]
    reviewed_exceptions: frozenset[str] = frozenset()  # element keys approved as benign extras


@dataclass(frozen=True)
class ClosureReport:
    issues: Mapping[str, tuple[str, ...]]  # class -> sorted keys; every class present

    @staticmethod
    def build(raw: Mapping[str, Iterable[str]]) -> "ClosureReport":
        return ClosureReport({c: tuple(sorted(set(raw.get(c, ())))) for c in CLOSURE_CLASSES})

    def pairs(self) -> set[tuple[str, str]]:
        return {(c, k) for c, keys in self.issues.items() for k in keys}

    @property
    def clean(self) -> bool:
        return not self.pairs()

    def nonempty(self) -> dict[str, list[str]]:
        return {c: list(k) for c, k in self.issues.items() if k}


@dataclass(frozen=True)
class RuleSet:
    rules: tuple[Rule, ...]
    hash: str = field(default="")

    @staticmethod
    def of(rules: Iterable[Rule]) -> "RuleSet":
        ordered = tuple(sorted(rules, key=lambda r: r.key))
        return RuleSet(ordered, content_hash([r.content_hash for r in ordered]))

    @staticmethod
    def active(rules: Iterable[Rule]) -> "RuleSet":
        """Invariant I-3: only ACTIVE_FOR_DEMO rules (activated in their review block)."""
        return RuleSet.of(r for r in rules if r.review.activated)

    def active_for(self, ctx: VariantContext, on: date) -> list[Rule]:
        return [r for r in self.rules if r.jurisdiction.value == ctx.market and r.in_effect(on)]


def values_equal(a: Any, b: Any) -> bool:
    """Structural value equality (canonical JSON), so 1 != True and dict key order is ignored."""
    return canonical_json(a) == canonical_json(b)


def resolve_label_value(ref: ValueRef, facts: Mapping[str, Any], language: str) -> Any:
    return ref.resolve(facts, language)
