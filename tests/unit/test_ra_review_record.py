"""The outside RA review is recorded as received: totals, rule files untouched."""

import re

from labeltwin.rules.loader import load_dataset
from labeltwin_api.config import REPO_ROOT

REVIEWS = REPO_ROOT / "docs" / "reviews"
RECORD = (REVIEWS / "2026-12-10-raghav-sharma-ra-review.md").read_text("utf-8")


def test_the_answer_sheet_matches_the_reported_totals() -> None:
    rows = re.findall(
        r"^\| (\d+) \| ([A-Z-]+) \| (.) \| (.) \| (.) \| (.) \| ([ACR]) \|$", RECORD, re.M
    )
    assert [int(r[0]) for r in rows] == list(range(1, 19))
    decisions = [r[6] for r in rows]
    assert (decisions.count("A"), decisions.count("C"), decisions.count("R")) == (5, 13, 0)
    accepted = {r[1] for r in rows if r[6] == "A"}
    assert accepted == {
        "EU-STERILE-INDICATION",
        "EU-AUTHORISED-REP",
        "EU-CUSTOM-MADE",
        "EU-DEVICE-NAME",
        "EU-MFR-NAME-ADDRESS",
    }


def test_every_reviewed_rule_exists_in_the_repository() -> None:
    names = {r[1] for r in re.findall(r"^\| (\d+) \| ([A-Z-]+) \|", RECORD, re.M)}
    ds = load_dataset()
    from labeltwin.rules.loader import PROPOSED_DIR, load_proposed_rule

    have = {r.key.split("@")[0] for r in ds.rules} | {
        load_proposed_rule(p.name).key.split("@")[0]
        for p in (ds.root / PROPOSED_DIR).glob("*.yaml")
    }
    assert names <= have  # every reviewed rule still exists
    # Rules the reviewer has not seen were added after the review (10 Dec): the Q5 split and 3 more.
    assert have - names == {
        "US-EXPIRY-PRESENCE-POLICY",
        "EU-STORAGE-CONDITIONS",
        "EU-IMMEDIATE-WARNING",
        "EU-INVESTIGATIONAL-WORDING",
        "EU-MANUFACTURE-DATE",  # second round, 10 Dec
        "US-METHOD-OF-USE",
    }


def test_the_record_states_what_the_report_does_not_say() -> None:
    assert "whether the reviewer is independent" in RECORD and "No rule file was changed" in RECORD
    assert "the key was not altered" in RECORD.lower() or "key was not altered" in RECORD.lower()
    assert (REVIEWS / "2026-12-10-raghav-sharma-ra-review-report.pdf").stat().st_size > 100_000


def test_the_frozen_task_c_key_is_untouched() -> None:
    import hashlib

    digest = hashlib.sha256(
        (REPO_ROOT / "data" / "oracle_manifests" / "change_events_v1.yaml").read_bytes()
    ).hexdigest()
    assert digest.startswith("d934f9a55dea36e6")  # the hash the kit records for the frozen key
