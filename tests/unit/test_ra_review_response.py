"""The response to the RA review tallies with the review, and says only what the tests back."""

import re

from labeltwin_api.config import REPO_ROOT

RESPONSE = (
    REPO_ROOT / "docs" / "reviews" / "2026-12-10-raghav-sharma-ra-review-response.md"
).read_text("utf-8")


def test_all_thirteen_change_requests_have_one_status_and_the_summary_counts_them() -> None:
    section = RESPONSE.split("## The 13 rules marked", 1)[1].split("## The 5 rules accepted", 1)[0]
    statuses = [
        m[1] for m in re.findall(r"^\| (\d+) \| [A-Z-]+ \| .*? \| \*\*([A-Z ,]+)", section, re.M)
    ]
    assert len(statuses) == 13
    done = sum(s.startswith("DONE") for s in statuses)
    partly = sum(s.startswith(("ALREADY", "PARTLY")) for s in statuses)
    open_ = sum(s.startswith("OPEN") for s in statuses)
    assert (done, partly, open_) == (1, 3, 9)
    assert "**1 is done in part**" in RESPONSE and "**9 are open**" in RESPONSE


def test_it_claims_no_agreement_by_the_reviewer_and_no_frozen_change() -> None:
    assert "Nothing here claims the\nreviewer has seen or agreed" in RESPONSE
    assert "No active rule file, no frozen answer key" in RESPONSE


def test_the_two_claims_proved_by_tests_name_their_test_file() -> None:
    assert RESPONSE.count("tests/unit/test_master_data_checks.py") == 2
    assert "tests/unit/test_us_date_split.py" in RESPONSE


def test_the_missing_requirements_table_matches_the_rules_that_exist() -> None:
    section = RESPONSE.split("## The 12 missing requirements", 1)[1]
    added = re.findall(r"^\| .*? \| .*? \| \*\*ADDED", section, re.M)
    # (k), (m) and the UDI-DI check are ADDED; (q) is ADDED in part
    assert len(added) == 4 and section.count("ADDED in part") == 1
    for rule in ("EU-STORAGE-CONDITIONS", "EU-IMMEDIATE-WARNING", "EU-INVESTIGATIONAL-WORDING"):
        assert (
            REPO_ROOT / "data" / "curated_rules" / "proposed" / (rule.lower() + ".yaml")
        ).is_file()
    assert "12 unit pouches" in section and "refuses to shrink" in section
