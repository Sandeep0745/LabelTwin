"""Scorecard phase 7 (FR-82, ADR-054): the IFU twin."""

import sys

import yaml

from labeltwin import ifu
from labeltwin.compiler.changes import parse_change
from labeltwin.rules.loader import load_dataset
from labeltwin_api.config import REPO_ROOT

sys.path.insert(0, str(REPO_ROOT / "scripts"))
import ifu_impact  # noqa: E402

DS = load_dataset()
SECTIONS = ifu.load_sections()


def test_every_section_cites_a_source_for_each_of_its_markets_and_is_unchecked() -> None:
    raw = yaml.safe_load(ifu.SECTIONS.read_text(encoding="utf-8"))["sections"]
    for s in raw:
        assert set(s["cite"]) == set(s["markets"]), s["id"]
        assert s["checked"] is False  # until a person reads the source
    assert len({s["id"] for s in raw}) == len(raw)


def test_the_frozen_approved_ifu_set_is_the_one_written_from_revision_c() -> None:
    assert ifu.load_baseline() == ifu.baseline_from(DS, SECTIONS)


def test_one_ifu_per_market_and_language_covering_every_sku() -> None:
    docs = ifu.documents(DS.family)
    assert sorted(docs) == ["EU-de", "EU-en", "EU-fr", "US-en"]
    assert all(len(skus) == len(DS.family.skus) for skus in docs.values())


def test_all_22_change_events_match_the_hand_written_key() -> None:
    d = ifu_impact.run()
    assert d["meta"]["events"] == 22
    assert [r["event"] for r in d["events"] if not r["correct"]] == []


def test_a_change_only_the_ifu_sees_is_reported() -> None:
    """No label rule reads the use-by flag (coverage gap M-1); the IFU's storage section does."""
    change = parse_change({"type": "facts", "skus": "all", "set": {"has_expiration_date": False}})
    docs = ifu.impact(DS, change)
    assert len(docs) == 4
    assert all(d.retired == ["STORAGE_SHELF_LIFE"] for d in docs)


def test_an_unknown_fact_never_drifts_silently() -> None:
    change = parse_change({"type": "facts", "skus": "all", "set": {"sterile": None}})
    for d in ifu.impact(DS, change):
        assert d.closure_after.UNKNOWN == ["STERILE_BARRIER_DAMAGED"]
        assert "STERILE_BARRIER_DAMAGED" not in d.closure_after.ORPHAN_REVIEW
