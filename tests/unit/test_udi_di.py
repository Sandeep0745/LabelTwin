"""MDR Annex VI Part C 3.9 as a check on the CHANGE between two states of the product (ADR-058)."""

import importlib.util
import json
import sys

import pytest

from labeltwin.compiler.changes import ChangeError, parse_change
from labeltwin.domain.hashing import content_hash
from labeltwin.rules.loader import DATA_DIR, load_dataset
from labeltwin.udi_di import ASSIGNED, REQUIRED, UNKNOWN, classify, impact, load_triggers
from labeltwin_api.config import REPO_ROOT

DS = load_dataset()
TRIG = load_triggers()


def test_the_saved_source_is_intact_and_quotes_3_9_with_every_listed_element() -> None:
    doc = json.loads((DATA_DIR / "sources" / "eu-mdr-annex-vi-part-c.json").read_text("utf-8"))
    assert doc["excerpts_sha256"] == content_hash(doc["excerpts"])
    text = doc["excerpts"]["Annex VI Part C, 3.9"]
    assert text.startswith("A new UDI-DI shall be required whenever there is a change")
    assert DS.sources.get("EU-MDR-ANNEX-VI-C") is not None
    for label in TRIG[
        "triggers"
    ].values():  # e.g. "(d) packaged sterile": the letter and words are in 3.9
        letter, words = label.split(") ", 1)
        assert f"{letter}) {words}" in text


def test_the_elements_not_modelled_are_named_in_the_data_file() -> None:
    raw = (DATA_DIR / "udi_di" / "triggers.yaml").read_text("utf-8")
    for letter in (
        "(b) device version or model",
        "(e) need for sterilization",
        "(g) critical warnings",
    ):
        assert letter in raw


def test_classification_of_one_pack() -> None:
    t = {"sterile": "(d) packaged sterile", "units_per_pack": "(f) quantity"}
    before = {"sterile": True, "units_per_pack": 5, "approved_gtin": "A"}
    assert classify(before, {**before, "sterile": False}, t) == (
        REQUIRED,
        ("(d) packaged sterile",),
    )
    assert classify(before, {**before, "sterile": False, "approved_gtin": "B"}, t)[0] == ASSIGNED
    assert classify(before, {**before, "sterile": None}, t) == (UNKNOWN, ("(d) packaged sterile",))
    both = classify(before, {**before, "sterile": None, "units_per_pack": 6}, t)
    assert both == (REQUIRED, ("(f) quantity",))  # a known change outranks an unknown one
    assert classify(before, {**before, "approved_gtin": "B"}, t) == (
        None,
        (),
    )  # a new GTIN alone is no trigger
    assert classify(before, dict(before), t) == (None, ())


def test_the_frozen_events_match_the_hand_written_expectation() -> None:
    spec = importlib.util.spec_from_file_location(
        "udi_di_impact", REPO_ROOT / "scripts" / "udi_di_impact.py"
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules["udi_di_impact"] = mod
    spec.loader.exec_module(mod)
    result = mod.run()
    assert result["events"] == 22 and result["disagreements"] == []
    assert {r["event"] for r in result["rows"] if r["pairs"]} == {
        "CE-08",
        "CE-09",
        "CE-10",
        "CE-19",
    }


@pytest.mark.parametrize(
    ("change", "status"),
    [
        ({"type": "facts", "skus": "all", "set": {"sterile": False}}, REQUIRED),
        ({"type": "facts", "skus": "all", "set": {"sterile": None}}, UNKNOWN),
        ({"type": "facts", "skus": "all", "set": {"device_name": "Another Trade Name"}}, REQUIRED),
    ],
)
def test_each_modelled_element_triggers(change: dict, status: str) -> None:  # type: ignore[type-arg]
    found = impact(DS, parse_change(change))
    assert found and {f.status for f in found} <= {status, REQUIRED}


def test_quantity_per_pack_cannot_be_changed_by_any_current_change_type() -> None:
    """3.9(f) is in the check, but units_per_pack belongs to the pack level, so a facts change
    is refused; the element is exercised in test_classification_of_one_pack."""
    with pytest.raises(ChangeError, match="comes from the pack level"):
        impact(DS, parse_change({"type": "facts", "skus": "all", "set": {"units_per_pack": 6}}))


def test_a_rule_change_alters_no_fact_so_flags_nothing() -> None:
    rule_change = {"type": "rule_version", "rule_id": "US-RX-ONLY", "new_version": "1.1"}
    assert impact(DS, parse_change(rule_change)) == []


def test_review_trigger_never_decides_and_ranks_last() -> None:
    from labeltwin.udi_di import REVIEW

    t = {"sterile": "(d) packaged sterile"}
    r = {"sterilization_method": "3.9 first sentence"}
    before = {"sterile": True, "sterilization_method": "EO", "approved_gtin": "A"}
    # method changed, still sterile: the code does not decide, it asks for review
    assert classify(before, {**before, "sterilization_method": "RADIATION"}, t, r) == (
        REVIEW,
        ("3.9 first sentence",),
    )
    # a listed element that changed outranks the review trigger
    after = {**before, "sterile": False, "sterilization_method": "RADIATION"}
    assert classify(before, after, t, r)[0] == REQUIRED
    # an unknown listed element outranks it too
    assert (
        classify(before, {**before, "sterile": None, "sterilization_method": "X"}, t, r)[0]
        == UNKNOWN
    )
    # nothing changed: nothing flagged; no GTIN is ever produced by the check
    assert classify(before, dict(before), t, r) == (None, ())


def test_ce08_radiation_change_needs_ra_review_on_every_pack() -> None:
    from labeltwin.compiler.changes import parse_change
    from labeltwin.rules.loader import load_dataset
    from labeltwin.udi_di import REVIEW

    ds = load_dataset()
    spec = {"type": "facts", "skus": "all", "set": {"sterilization_method": "RADIATION"}}
    found = impact(ds, parse_change(spec))
    assert found and {f.status for f in found} == {REVIEW}
    assert all(f.gtin_after == f.gtin_before for f in found)  # no identifier invented
    assert {f.pack_level for f in found} == {
        p.level.value for s in ds.family.skus for p in s.pack_levels
    }
