"""D-005: the adjudication kit lists exactly the engine's flags beyond frozen key v1, explains each
one with a structured category, and only scores a sheet a reviewer has fully classified.
The frozen key file is read, never written."""

import csv
import hashlib
import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]
KEY = ROOT / "data" / "oracle_manifests" / "change_events_v1.yaml"


@pytest.fixture(scope="module")
def kit() -> ModuleType:
    spec = importlib.util.spec_from_file_location("d005", ROOT / "scripts" / "d005_adjudication.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def rows(kit: ModuleType) -> list[dict[str, str]]:
    before = hashlib.sha256(KEY.read_bytes()).hexdigest()
    out = kit.extra_rows()
    assert hashlib.sha256(KEY.read_bytes()).hexdigest() == before
    return out


def test_the_48_extra_flags_are_printed_only(rows: list[dict[str, str]]) -> None:
    by_event: dict[str, set[str]] = {}
    for r in rows:
        by_event.setdefault(r["event"], set()).add(r["impact_categories"])
    assert len(rows) == 48
    assert {e: len([r for r in rows if r["event"] == e]) for e in by_event} == {
        "CE-11": 8,
        "CE-17": 8,
        "CE-22": 32,
    }
    assert by_event == {
        "CE-11": {"BARCODE_CONTENT_CHANGE"},
        "CE-17": {"HEADER_CHANGE"},
        "CE-22": {"BARCODE_CONTENT_CHANGE"},
    }
    assert all(r["obligation_level"] == "no" for r in rows)
    assert all(r["classification"] == "" for r in rows)


def _write(path: Path, rows: list[dict[str, str]], kit: ModuleType) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        f.write("# test sheet\n")
        w = csv.DictWriter(f, kit.COLUMNS)
        w.writeheader()
        w.writerows(rows)


def test_score_rejects_an_unfilled_sheet(
    kit: ModuleType, rows: list[dict[str, str]], tmp_path: Path
) -> None:
    p = tmp_path / "blank.csv"
    _write(p, rows, kit)
    assert kit.cmd_score(p) == 1


def test_score_rejects_a_partial_sheet(
    kit: ModuleType, rows: list[dict[str, str]], tmp_path: Path
) -> None:
    p = tmp_path / "partial.csv"
    filled = [{**r, "classification": "AMBIGUOUS_REQUIREMENT", "reviewer_id": "T"} for r in rows]
    _write(p, filled[:-1], kit)
    assert kit.cmd_score(p) == 1


def test_score_accepts_a_complete_sheet(
    kit: ModuleType, rows: list[dict[str, str]], tmp_path: Path
) -> None:
    # Mechanics only: the classifications here are placeholders, not an adjudication.
    p = tmp_path / "filled.csv"
    filled = [{**r, "classification": "AMBIGUOUS_REQUIREMENT", "reviewer_id": "T"} for r in rows]
    _write(p, filled, kit)
    assert kit.cmd_score(p) == 0
