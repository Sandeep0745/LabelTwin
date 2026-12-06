"""Typed, whitelisted applicability DSL with three-valued (Kleene) logic. FR-05, FR-10.

Grammar (YAML/JSON):
    {all: [P, ...]}   {any: [P, ...]}   {not: P}
    {fact: <key>, eq|ne: <scalar>}   {fact: <key>, in: [<scalar>, ...]}
    {fact: <key>, present: bool}
    {context: market|pack_level|language|sku, eq|ne|in: ...}

Predicates are parsed into Pydantic models and interpreted. Nothing is ever executed as code.
A fact that is missing or null is UNKNOWN, never FALSE (PROJECT.md §3.1 condition 4).
"""

from collections.abc import Mapping
from enum import StrEnum
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Discriminator, Field, Tag, model_validator

from labeltwin.domain.keys import FACT_KEY_PATTERN

ContextKey = Literal["market", "pack_level", "language", "sku"]
Scalar = bool | int | float | str


class Tri(StrEnum):
    TRUE = "TRUE"
    FALSE = "FALSE"
    UNKNOWN = "UNKNOWN"


def _tri(value: bool) -> Tri:
    return Tri.TRUE if value else Tri.FALSE


def _same(a: Any, b: Any) -> bool:
    """Strict equality: True != 1 and '1' != 1. String enums compare by value (CLAUDE.md §8)."""
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, int | float) and isinstance(b, int | float):
        return a == b
    if isinstance(a, str) and isinstance(b, str):
        return str(a) == str(b)
    return False


class _Node(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)


class Compare(_Node):
    fact: Annotated[str, Field(pattern=FACT_KEY_PATTERN)] | None = None
    context: ContextKey | None = None
    eq: Scalar | None = None
    ne: Scalar | None = None
    in_: list[Scalar] | None = Field(default=None, alias="in")
    present: bool | None = None

    @model_validator(mode="after")
    def _exactly_one_subject_and_operator(self) -> "Compare":
        if self.in_ is not None and not self.in_:
            raise ValueError("'in' needs at least one value")
        if (self.fact is None) == (self.context is None):
            raise ValueError("a comparison needs exactly one of 'fact' or 'context'")
        ops = [op for op in ("eq", "ne", "in_", "present") if getattr(self, op) is not None]
        if len(ops) != 1:
            raise ValueError("a comparison needs exactly one operator: eq, ne, in or present")
        if self.context is not None and self.present is not None:
            raise ValueError("'present' applies to facts, not context")
        return self

    def evaluate(self, facts: Mapping[str, Any], ctx: Mapping[str, Any]) -> Tri:
        value = facts.get(self.fact) if self.fact is not None else ctx.get(self.context or "")
        if self.present is not None:
            return _tri((value is not None) == self.present)
        if value is None:
            return Tri.UNKNOWN
        if self.eq is not None:
            return _tri(_same(value, self.eq))
        if self.ne is not None:
            return _tri(not _same(value, self.ne))
        assert self.in_ is not None
        return _tri(any(_same(value, v) for v in self.in_))

    def facts_used(self) -> set[str]:
        return {self.fact} if self.fact else set()


class All(_Node):
    all: Annotated[list["Predicate"], Field(min_length=1)]

    def evaluate(self, facts: Mapping[str, Any], ctx: Mapping[str, Any]) -> Tri:
        results = [p.evaluate(facts, ctx) for p in self.all]
        if Tri.FALSE in results:
            return Tri.FALSE
        return Tri.UNKNOWN if Tri.UNKNOWN in results else Tri.TRUE

    def facts_used(self) -> set[str]:
        return set().union(*(p.facts_used() for p in self.all))


class AnyOf(_Node):
    any: Annotated[list["Predicate"], Field(min_length=1)]

    def evaluate(self, facts: Mapping[str, Any], ctx: Mapping[str, Any]) -> Tri:
        results = [p.evaluate(facts, ctx) for p in self.any]
        if Tri.TRUE in results:
            return Tri.TRUE
        return Tri.UNKNOWN if Tri.UNKNOWN in results else Tri.FALSE

    def facts_used(self) -> set[str]:
        return set().union(*(p.facts_used() for p in self.any))


class Not(_Node):
    not_: Annotated["Predicate", Field(alias="not")]

    def evaluate(self, facts: Mapping[str, Any], ctx: Mapping[str, Any]) -> Tri:
        inner = self.not_.evaluate(facts, ctx)
        return {Tri.TRUE: Tri.FALSE, Tri.FALSE: Tri.TRUE, Tri.UNKNOWN: Tri.UNKNOWN}[inner]

    def facts_used(self) -> set[str]:
        return self.not_.facts_used()


def _kind(v: Any) -> str:
    if isinstance(v, dict):
        for key in ("all", "any", "not"):
            if key in v:
                return key
        return "compare"
    if isinstance(v, All):
        return "all"
    if isinstance(v, AnyOf):
        return "any"
    if isinstance(v, Not):
        return "not"
    return "compare"


Predicate = Annotated[
    Annotated[All, Tag("all")]
    | Annotated[AnyOf, Tag("any")]
    | Annotated[Not, Tag("not")]
    | Annotated[Compare, Tag("compare")],
    Discriminator(_kind),
]

All.model_rebuild()
AnyOf.model_rebuild()
Not.model_rebuild()


class _PredicateDoc(BaseModel):
    predicate: Predicate


def parse_predicate(raw: Any) -> Predicate:
    return _PredicateDoc.model_validate({"predicate": raw}).predicate
