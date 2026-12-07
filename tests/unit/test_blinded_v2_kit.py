"""Fix 5 (7 Dec 2026): the second pre-registered AI run can only start from a frozen case file
written by an outside preparer. The kit itself contains no case and no expected outcome."""

import pytest
import yaml
from scripts.freeze_blinded_cases import PLACEHOLDER, freeze

from labeltwin.ai.blinded import FrozenFileChanged, frozen_entry, load_cases
from labeltwin.ai.corpus import CORPUS_DIR

TEMPLATE = "blinded_v2_TEMPLATE.yaml"


def test_v1_still_loads_unchanged() -> None:
    assert len(load_cases()) == frozen_entry()["cases"] == 10


def test_an_unfrozen_case_file_can_never_be_run() -> None:
    with pytest.raises(FrozenFileChanged, match="never frozen"):
        load_cases(cases_file=TEMPLATE)


def test_the_template_is_empty_and_cannot_be_frozen() -> None:
    raw = (CORPUS_DIR / TEMPLATE).read_text("utf-8")
    data = yaml.safe_load(raw)
    assert data["prepared_by"] == PLACEHOLDER  # no author filled in by the system builder
    for case in data["cases"]:  # no expected outcome written by the system builder
        assert case["expected"]["outcome"] == PLACEHOLDER
    with pytest.raises(SystemExit, match=PLACEHOLDER):
        freeze(TEMPLATE)


def test_a_frozen_file_is_never_refrozen() -> None:
    with pytest.raises(SystemExit, match="already frozen"):
        freeze("blinded_v1.yaml")
