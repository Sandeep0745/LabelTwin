"""Review fix 5 tooling (ADR-024). The intake used here is a TOOLING TEST written by Claude in
tests/fixtures/independent_sample/; it is not an independent case and feeds no result."""

import shutil
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

from labeltwin.evaluation import independent as ind
from labeltwin.rules.loader import Dataset, load_dataset
from labeltwin_api.config import REPO_ROOT

SAMPLE = REPO_ROOT / "tests" / "fixtures" / "independent_sample"
TEMPLATE = REPO_ROOT / "data" / "independent_challenge" / "template"
sys.path.insert(0, str(REPO_ROOT / "scripts"))
import independent_challenge as cli  # noqa: E402


@pytest.fixture(scope="module")
def base() -> Dataset:
    return load_dataset()


@pytest.fixture
def intake_dir(tmp_path: Path) -> Path:
    d = tmp_path / "tst-100"
    shutil.copytree(SAMPLE, d)
    return d


def edit(d: Path, name: str, fn: Any) -> None:
    data = yaml.safe_load((d / name).read_text("utf-8"))
    fn(data)
    (d / name).write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), "utf-8")


def test_template_keeps_the_exact_fact_vocabulary(base: Dataset) -> None:
    raw = yaml.safe_load((TEMPLATE / "family.yaml").read_text("utf-8"))
    vocab = {k: v for k, v in raw["fact_vocabulary"].items()}
    assert set(vocab) == set(base.family.fact_vocabulary)
    with pytest.raises(ind.IntakeError, match=r"family\.yaml"):
        ind.load_intake(TEMPLATE, base)  # unfilled template is refused with the file named


def test_check_never_compiles_a_case(
    base: Dataset, intake_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`check` must not reveal an answer: compiling or rendering during check is an error."""

    def boom(*_a: Any, **_k: Any) -> None:
        raise AssertionError("check compiled or rendered a case")

    monkeypatch.setattr(ind, "simulate_change", boom)
    monkeypatch.setattr(ind, "author", boom)
    assert ind.check(ind.load_intake(intake_dir, base), base) == []


@pytest.mark.parametrize(
    "file,mutate,message",
    [
        (
            "preparer.yaml",
            lambda d: d["statements"].update(did_not_build_labeltwin_rules=False),
            "did_not_build_labeltwin_rules",
        ),
        ("family.yaml", lambda d: d.update(product_id="CVC-7020"), "second family"),
        (
            "family.yaml",
            lambda d: d["fact_vocabulary"]["device_name"].update(description="edited"),
            "fact_vocabulary",
        ),
        ("cases.yaml", lambda d: d["artwork_cases"].pop(0), "WRONG_SYMBOL_IMAGE"),
        (
            "cases.yaml",
            lambda d: d["change_cases"][2].update(creates_new_requirement=False),
            "at least 3",
        ),
        (
            "cases.yaml",
            lambda d: d["change_cases"][1].update(change=d["change_cases"][0]["change"]),
            "distinct",
        ),
        (
            "cases.yaml",
            lambda d: d["change_cases"][0]["expected"][0].update(created=["NOPE_KEY"]),
            "unknown element key NOPE_KEY",
        ),
        ("cases.yaml", lambda d: d["artwork_cases"][0].update(expect="MAYBE"), "BLOCKED or PASSES"),
        (
            "cases.yaml",
            lambda d: d["artwork_cases"][1]["variant"].update(language="it"),
            "does not exist",
        ),
    ],
)
def test_check_names_each_problem(
    base: Dataset, intake_dir: Path, file: str, mutate: Any, message: str
) -> None:
    edit(intake_dir, file, mutate)
    problems = ind.check(ind.load_intake(intake_dir, base), base)
    assert any(message in p for p in problems), problems


def test_wrong_gtin_check_digit_gets_the_right_one(base: Dataset, intake_dir: Path) -> None:
    edit(
        intake_dir,
        "family.yaml",
        lambda d: d["skus"][0]["pack_levels"][0].update(gtin="00614141709900"),
    )
    with pytest.raises(ind.IntakeError, match="00614141709900 -> 00614141709908"):
        ind.load_intake(intake_dir, base)


def test_freeze_then_any_edit_is_refused(base: Dataset, intake_dir: Path) -> None:
    with pytest.raises(ind.FrozenChanged, match="not frozen"):
        ind.verify_frozen(intake_dir)
    ind.freeze(intake_dir)
    assert ind.verify_frozen(intake_dir)["files"]
    with pytest.raises(ind.FrozenChanged, match="never re-frozen"):
        ind.freeze(intake_dir)
    (intake_dir / "cases.yaml").write_text(
        (intake_dir / "cases.yaml").read_text("utf-8") + "\n# edited\n", "utf-8"
    )
    with pytest.raises(ind.FrozenChanged, match="cases.yaml"):
        ind.verify_frozen(intake_dir)


def _add_change_case(d: Path, case: dict[str, Any]) -> None:
    edit(d, "cases.yaml", lambda c: c["change_cases"].append(case))


def test_no_impact_case_with_empty_expected_is_accepted_and_scored(
    base: Dataset, intake_dir: Path
) -> None:
    """A 'nothing is affected' probe (`expected: []`) is valid; README: unlisted = not impacted."""
    _add_change_case(
        intake_dir,
        {
            "id": "IC-90",
            "title": "resubmit the existing 24-month shelf life",
            "change": {"type": "facts", "skus": "all", "set": {"shelf_life_months": 24}},
            "creates_new_requirement": False,
            "expected": [],
            "why": "The printed expiry and all rule requirements stay the same.",
        },
    )
    _add_change_case(
        intake_dir,
        {
            "id": "IC-91",
            "title": "becomes a prescription device, wrongly expected to affect nothing",
            "change": {"type": "facts", "skus": "all", "set": {"rx_device": True}},
            "creates_new_requirement": False,
            "expected": [],
            "why": "Deliberately wrong: US-RX-ONLY applies, so US labels are impacted.",
        },
    )
    intake = ind.load_intake(intake_dir, base)
    problems = ind.check(intake, base)
    assert not [p for p in problems if "IC-90" in p or "IC-91" in p], problems
    results = {r.case_id: r for r in ind.run_all(intake)}
    assert results["IC-90"].agree
    assert results["IC-90"].expected.startswith("0 variants impacted")
    assert not results["IC-91"].agree


def test_missing_expected_is_still_refused(base: Dataset, intake_dir: Path) -> None:
    _add_change_case(
        intake_dir,
        {
            "id": "IC-92",
            "title": "no expected key at all",
            "change": {"type": "facts", "skus": "all", "set": {"shelf_life_months": 36}},
            "why": "Forgot to write the expectation.",
        },
    )
    problems = ind.check(ind.load_intake(intake_dir, base), base)
    assert "cases.yaml IC-92: 'expected' is required (use [] if no label is affected)" in problems


def test_scoring_agrees_and_disagrees_with_the_same_oracle_code(
    base: Dataset, intake_dir: Path
) -> None:
    results = {r.case_id: r for r in ind.run_all(ind.load_checked(intake_dir, base))}
    assert all(results[c].agree for c in ("IC-01", "IC-02", "IA-01", "IA-02"))
    # The tooling key lists EU labels only. The US barcodes also gain the lot field.
    assert not results["IC-03"].agree
    assert any("US-en impacted: expected False, got True" in d for d in results["IC-03"].details)
    assert "newly required: RX_STATEMENT" in results["IC-02"].found
    wrong = results["IC-04"]  # the fixture's deliberately wrong expectation
    assert not wrong.agree
    assert any("retired: expected [], got ['STERILE_INDICATION']" in d for d in wrong.details)
    assert results["IA-01"].found == "BLOCKED"
    assert "SYMBOL_IMAGE_MISMATCH" in results["IA-01"].details[0]


def test_cli_run_writes_a_one_page_table_and_never_overwrites(
    intake_dir: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cli, "HOME", intake_dir.parent)
    monkeypatch.setattr(cli, "OUT_ROOT", tmp_path / "out")
    monkeypatch.setattr(sys, "argv", ["x", "run", intake_dir.name])
    with pytest.raises(SystemExit, match="not frozen"):
        cli.main()
    ind.freeze(intake_dir)
    assert cli.main() == 0
    (run,) = (tmp_path / "out").iterdir()
    table = (run / "results.md").read_text("utf-8")
    assert "Prepared by:** Tooling test (Claude)" in table
    assert "**Agreement: 4/6 cases**" in table
    assert "| IC-04 |" in table and "**no**" in table
    assert "191/192" in table  # stated as separate from the frozen benchmark
