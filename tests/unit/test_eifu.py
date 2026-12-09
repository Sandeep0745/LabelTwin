"""Scorecard phase 3 (ADR-056): eIFU checked against Implementing Regulation (EU) 2025/1234."""

import json

from labeltwin.domain.hashing import content_hash
from labeltwin.eifu import SOURCE, check, load_eifu
from labeltwin.rules.loader import DATA_DIR, load_dataset

BASE = {
    "intended_users": ["professional"],
    "lay_use_foreseeable": False,
    "ifu_form": "electronic",
    "ifu_url": "https://example.test/ifu",
}


def statuses(**change: object) -> list[tuple[str, str]]:
    return [(f.status, f.clause) for f in check({**BASE, **change})]


def test_the_shipped_baseline_is_paper_and_clean() -> None:
    config = load_eifu()
    assert config["ifu_form"] == "paper" and check(config) == []


def test_a_complete_professional_eifu_passes() -> None:
    assert statuses() == []


def test_lay_use_forces_paper() -> None:
    assert statuses(lay_use_foreseeable=True) == [("UNMET", "Art. 3(2)")]
    assert statuses(intended_users=["professional", "lay"]) == [("UNMET", "Art. 3(1)")]


def test_the_udi_database_needs_the_internet_address() -> None:
    assert statuses(ifu_url=None) == [("UNMET", "Art. 7(3)")]


def test_a_choice_nobody_made_is_unknown_not_fine() -> None:
    assert statuses(lay_use_foreseeable=None) == [("UNKNOWN", "Art. 3(2)")]
    assert statuses(intended_users=[]) == [("UNKNOWN", "Art. 3(1)")]
    assert statuses(ifu_form=None) == [("UNKNOWN", "Art. 3")]


def test_the_cited_text_is_the_saved_official_text() -> None:
    doc = json.loads((DATA_DIR / "sources" / "eu-impl-2025-1234.json").read_text("utf-8"))
    assert doc["excerpts_sha256"] == content_hash(doc["excerpts"])
    assert "lay persons in paper form" in doc["excerpts"]["Art. 1(3) (new Art. 3(2) of 2021/2226)"]
    assert load_dataset().sources.get(SOURCE) is not None
