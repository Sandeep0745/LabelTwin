"""Outside reader check tooling. The labels and answers here are TOOLING TESTS written by Claude for
temporary folders. They use other labels than the real pack, which the app never checks here."""

import json
import sys
from pathlib import Path

import pytest
import yaml

from labeltwin_api.config import REPO_ROOT

sys.path.insert(0, str(REPO_ROOT / "scripts"))
import outside_reader_test as t

CASES = [
    {"id": "L01", "variant": "CVC-7020-15-1L:unit:EU-en", "mistake": None, "why": "Correct"},
    {
        "id": "L02",
        "variant": "CVC-7020-20-1L:shelf:US-en",
        "mistake": {"item": "MANUFACTURER_ADDRESS", "text": "9 Other Road, Kochi (FICTIONAL)"},
        "why": "Other address",
    },
]


@pytest.fixture
def home(tmp_path: Path) -> t.Home:
    h = t.Home(tmp_path)
    h.key.parent.mkdir()
    h.returned.mkdir()
    h.key.write_text(yaml.safe_dump({"labels": CASES}), encoding="utf-8")
    t.build(h)
    return h


def sheet(h: t.Home, name: str, sep: str = ",", encoding: str = "utf-8-sig") -> None:
    rows = [
        t.FIELDS,
        ["Q1", "", "Test", "", ""],
        ["Q2", "", "tooling", "", ""],
        ["Q3", "", "No", "", ""],
        ["L01", "", "ok", "", ""],
        ["L02", "", "Wrong", "item 3", "é"],
        ["M1", "", "L01", "9", "PRINT: OTHER-LOT"],
        ["M2", "", "L02", "99", "REMOVE"],
    ]
    (h.returned / name).write_bytes("\r\n".join(sep.join(r) for r in rows).encode(encoding))


def test_build_lock_and_score(home: t.Home) -> None:
    with pytest.raises(t.TestError, match="lock"):
        t.score(home)
    t.lock(home)
    with pytest.raises(t.TestError, match="never rebuilt"):
        t.build(home)
    with pytest.raises(t.TestError, match="no answer sheet"):
        t.score(home)
    sheet(home, "a.csv")
    sheet(home, "b.csv", ";", "cp1252")  # Excel with European settings
    out = t.score(home)
    body = json.loads((out / "results.json").read_text(encoding="utf-8"))
    assert body["app_changed_since_lock"] is False
    assert body["app_counts"]["found"] == 1 and body["app_counts"]["false_alarms"] == 0
    for reader in body["testers"]:
        assert reader["outside"] is True
        c = reader["counts"]
        assert (c["found"], c["right_item"], c["false_alarms"], c["no_answer"]) == (1, 1, 0, 0)
        made, unusable = reader["own"]
        assert made["item"] == "LOT_NUMBER" and made["app"]["says"] == "WRONG"
        assert "item number" in unusable["not_usable"]
    assert "not an independent test" in (out / "results.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("part", ["key", "pack", "label"])
def test_a_changed_file_is_never_scored(home: t.Home, part: str) -> None:
    t.lock(home)
    sheet(home, "a.csv")
    f = {"key": home.key, "pack": home.pack, "label": home.labels / "L01.pdf"}[part]
    f.write_bytes(f.read_bytes() + b"\n")
    with pytest.raises(t.TestError, match="changed"):
        t.score(home)


@pytest.mark.parametrize(
    "mistake",
    [
        {"item": "NOT_THERE", "remove": True},
        {"item": "LOT_NUMBER", "text": "DEMO-LOT-001"},
        {"item": "UDI_DI", "gtin": "123"},
        {"item": "CE_MARK", "symbol": "SMILEY"},
        {"item": "CE_MARK", "text": "CE"},
    ],
)
def test_a_mistake_that_cannot_be_printed_is_refused(mistake: dict[str, object]) -> None:
    with pytest.raises(t.TestError):
        t.spoil(t.make_checker("CVC-7020-15-1L:unit:EU-en").plan, mistake)


def test_the_real_pack_holds_no_answers_and_matches_its_lock() -> None:
    import zipfile

    h = t.Home()
    with zipfile.ZipFile(h.pack) as z:
        assert sorted(z.namelist()) == ["answers.csv", "labels-booklet.pdf"]
    locked = json.loads(h.lock.read_text(encoding="utf-8"))
    assert t._locked_files(h) == locked["files"]
