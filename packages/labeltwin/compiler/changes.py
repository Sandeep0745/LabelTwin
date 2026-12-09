"""Change specifications and how they are applied to in-memory copies of the inputs.

Applying a change never mutates the Dataset: it rebuilds a new ProductFamily (re-validated, so an
invalid GTIN or a disallowed value is rejected, not simulated) and/or a new rule list.
"""

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Discriminator, Field, field_validator

from labeltwin.domain.catalog import ProductFamily
from labeltwin.domain.enums import PackLevel, SourceSystem
from labeltwin.domain.keys import FACT_KEY_PATTERN, UPPER_KEY
from labeltwin.rules.loader import DatasetError, load_proposed_rule
from labeltwin.rules.schema import Rule


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class FactsChange(_Strict):
    type: Literal["facts"]
    skus: Literal["all"] | Annotated[list[str], Field(min_length=1)]
    set: dict[Annotated[str, Field(pattern=FACT_KEY_PATTERN)], Any] = Field(min_length=1)


class PackGtinChange(_Strict):
    type: Literal["pack_gtin"]
    sku: str
    pack_level: PackLevel
    gtin: str


class ObservationsChange(_Strict):
    type: Literal["observations"]
    sku: str
    field_key: Annotated[str, Field(pattern=FACT_KEY_PATTERN)]
    values: dict[SourceSystem, Any] = Field(min_length=1)


class RuleVersionChange(_Strict):
    type: Literal["rule_version"]
    rule_id: str
    new_version: Annotated[str, Field(pattern=r"^\d+\.\d+$")]
    remove_obligations: list[Annotated[str, Field(pattern=UPPER_KEY)]] = []


class ProposedRuleRef(_Strict):
    """A rule file in curated_rules/proposed/. `content_hash` pins the exact rule meaning the
    reviewer approved."""

    rule_file: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{0,60}\.yaml$")]
    content_hash: Annotated[str, Field(pattern=r"^sha256:[0-9a-f]{64}$")]


class RuleAddChange(ProposedRuleRef):
    """ADR-023: add one reviewed rule (e.g. an accepted AI proposal)."""

    type: Literal["rule_add"]


class RulesAddChange(_Strict):
    """ADR-038: add several reviewed rules in one change, so each label is redrawn, checked and
    signed once. All of them apply or none does."""

    type: Literal["rules_add"]
    rules: Annotated[list[ProposedRuleRef], Field(min_length=2, max_length=20)]

    @field_validator("rules")
    @classmethod
    def _no_repeats(cls, v: list[ProposedRuleRef]) -> list[ProposedRuleRef]:
        files = [r.rule_file for r in v]
        if len(files) != len(set(files)):
            raise ValueError("the same rule file is listed twice")
        return v


ChangeSpec = Annotated[
    FactsChange
    | PackGtinChange
    | ObservationsChange
    | RuleVersionChange
    | RuleAddChange
    | RulesAddChange,
    Discriminator("type"),
]


class _ChangeDoc(BaseModel):
    change: ChangeSpec


def parse_change(raw: Any) -> ChangeSpec:
    return _ChangeDoc.model_validate({"change": raw}).change


class ChangeError(ValueError):
    """The change cannot be applied (unknown SKU/rule, observed field edited directly, ...)."""


def changed_skus(family: ProductFamily, change: ChangeSpec) -> set[str]:
    all_skus = {s.id for s in family.skus}
    if isinstance(change, FactsChange):
        return all_skus if change.skus == "all" else set(change.skus)
    if isinstance(change, PackGtinChange | ObservationsChange):
        return {change.sku}
    return all_skus  # a rule change can touch every SKU


def apply_change(
    family: ProductFamily, rules: list[Rule], revision: str, change: ChangeSpec
) -> tuple[ProductFamily, list[Rule]]:
    raw = family.model_dump(mode="json")
    sku_ids = {s["id"] for s in raw["skus"]}

    if isinstance(change, FactsChange):
        targets = sku_ids if change.skus == "all" else set(change.skus)
        if not targets <= sku_ids:
            raise ChangeError(f"unknown SKU(s): {sorted(targets - sku_ids)}")
        observed = {
            (o["sku"], o["field_key"]) for o in raw["observations"] if o["revision"] == revision
        }
        for sku in raw["skus"]:
            if sku["id"] not in targets:
                continue
            for key in change.set:
                if (sku["id"], key) in observed:
                    raise ChangeError(
                        f"{key!r} comes from source systems for {sku['id']}; "
                        "use an 'observations' change"
                    )
            snap = _snapshot(sku, revision)
            snap["facts"] = {**snap.get("facts", {}), **change.set}
        return _revalidate(raw), rules

    if isinstance(change, PackGtinChange):
        sku = _sku(raw, change.sku)
        pack = next((p for p in sku["pack_levels"] if p["level"] == change.pack_level.value), None)
        if pack is None:
            raise ChangeError(f"{change.sku} has no {change.pack_level.value} pack level")
        pack["gtin"] = change.gtin
        return _revalidate(raw), rules

    if isinstance(change, ObservationsChange):
        _sku(raw, change.sku)
        raw["observations"] = [
            o
            for o in raw["observations"]
            if not (
                o["sku"] == change.sku
                and o["revision"] == revision
                and o["field_key"] == change.field_key
            )
        ] + [
            {
                "sku": change.sku,
                "revision": revision,
                "field_key": change.field_key,
                "source_system": system.value,
                "value": value,
                "source_ref": f"simulated change ({system.value})",
            }
            for system, value in sorted(change.values.items())
        ]
        return _revalidate(raw), rules

    if isinstance(change, RuleAddChange):
        return family, _add_proposed(family, rules, change)
    if isinstance(change, RulesAddChange):
        for ref in change.rules:
            rules = _add_proposed(family, rules, ref)
        return family, rules

    # Rule version change: replace the active version of the rule with a new version.
    old = next((r for r in rules if r.id == change.rule_id), None)
    if old is None:
        raise ChangeError(f"unknown rule {change.rule_id}")
    if change.new_version == old.version:
        raise ChangeError("new_version must differ from the current version")
    data = old.model_dump(mode="json", by_alias=True, exclude_none=True)
    data["version"] = change.new_version
    missing = set(change.remove_obligations) - {o["element_key"] for o in data["obligations"]}
    if missing:
        raise ChangeError(f"{old.id} has no obligation(s) {sorted(missing)}")
    data["obligations"] = [
        o for o in data["obligations"] if o["element_key"] not in set(change.remove_obligations)
    ]
    try:
        new_rule = Rule.model_validate(data)
    except ValueError as exc:
        raise ChangeError(f"the new rule version is invalid: {exc}") from exc
    return family, [new_rule if r is old else r for r in rules]


def _add_proposed(family: ProductFamily, rules: list[Rule], ref: ProposedRuleRef) -> list[Rule]:
    try:
        rule = load_proposed_rule(ref.rule_file)
    except DatasetError as exc:
        raise ChangeError(str(exc)) from exc
    if rule.content_hash != ref.content_hash:
        raise ChangeError(
            f"{ref.rule_file} changed since it was reviewed: content hash "
            f"{rule.content_hash} is not {ref.content_hash}"
        )
    same = next((r for r in rules if r.id == rule.id), None)
    if same is not None:
        if same.content_hash == rule.content_hash:
            return rules  # already in effect (e.g. released earlier): no change
        raise ChangeError(f"rule {rule.id} already exists; use a rule_version change")
    unknown = sorted(rule.facts_used() - set(family.all_vocabulary))
    if unknown:
        raise ChangeError(f"{rule.id} uses facts the product does not model: {unknown}")
    return [*rules, rule]


def _sku(raw: dict[str, Any], sku_id: str) -> dict[str, Any]:
    sku: dict[str, Any] | None = next((s for s in raw["skus"] if s["id"] == sku_id), None)
    if sku is None:
        raise ChangeError(f"unknown SKU {sku_id}")
    return sku


def _snapshot(sku: dict[str, Any], revision: str) -> dict[str, Any]:
    snap: dict[str, Any] | None = next(
        (s for s in sku["snapshots"] if s["revision"] == revision), None
    )
    if snap is None:
        raise ChangeError(f"{sku['id']} has no revision {revision}")
    return snap


def _revalidate(raw: dict[str, Any]) -> ProductFamily:
    try:
        return ProductFamily.model_validate(raw)
    except ValueError as exc:
        raise ChangeError(f"the changed product data is invalid: {exc}") from exc
