"""RA review Q5: the US date format and the date-presence policy are two separate rules."""

import dataclasses
from datetime import date

from labeltwin.compiler.model import RuleSet, VariantContext
from labeltwin.compiler.simulate import compile_variant
from labeltwin.rules.loader import load_dataset, load_proposed_rule

BASE = load_dataset()
FORMAT = load_proposed_rule("us-date-format.yaml")
POLICY = load_proposed_rule("us-expiry-presence-policy.yaml")
CTX = VariantContext("CVC-7020-15-1L", "unit", "US", "en")


def element_rules(*extra):  # type: ignore[no-untyped-def]
    ds = dataclasses.replace(BASE, rules=[*BASE.rules, *extra])
    compiled = compile_variant(
        ds.family, ds.baseline.revision, CTX, RuleSet.active(ds.rules), date(2026, 12, 10)
    )
    ob = compiled.obligations.get("USE_BY_DATE")
    return None if ob is None else sorted(ob.justifications)


def test_both_rules_justify_the_one_element_and_either_stands_alone() -> None:
    assert element_rules() is None  # neither is active by itself
    assert element_rules(FORMAT, POLICY) == ["US-DATE-FORMAT@1.0", "US-EXPIRY-PRESENCE-POLICY@1.0"]
    # Drop the policy and the format duty remains; drop the format and the policy remains.
    assert element_rules(FORMAT) == ["US-DATE-FORMAT@1.0"]
    assert element_rules(POLICY) == ["US-EXPIRY-PRESENCE-POLICY@1.0"]


def test_the_format_check_survives_the_merge_of_the_two_rules() -> None:
    rules = [*BASE.rules, FORMAT, POLICY]
    compiled = compile_variant(
        BASE.family, BASE.baseline.revision, CTX, RuleSet.active(rules), date(2026, 12, 10)
    )
    assert compiled.obligations["USE_BY_DATE"].constraint == "use_by_date_next_to_symbol_yyyy_mm_dd"


def test_the_policy_is_labelled_as_policy_not_law() -> None:
    assert POLICY.source.basis.value == "demo" and "not a legal requirement" in POLICY.title
    assert "NOT LAW" in (
        BASE.root / "curated_rules" / "proposed" / "us-expiry-presence-policy.yaml"
    ).read_text("utf-8")


def test_the_engine_limit_stays_documented_next_to_the_format_rule() -> None:
    text = (BASE.root / "curated_rules" / "proposed" / "us-date-format.yaml").read_text("utf-8")
    assert "KNOWN LIMIT (open)" in text and "US-EXPIRY-PRESENCE-POLICY" in text
