"""The RA review packet is generated from the rule files and says nothing untrue about reviews."""

import importlib.util
import sys

from labeltwin.rules.loader import load_dataset
from labeltwin_api.config import REPO_ROOT

spec = importlib.util.spec_from_file_location("ra_packet", REPO_ROOT / "scripts" / "ra_packet.py")
assert spec and spec.loader
rp = importlib.util.module_from_spec(spec)
sys.modules["ra_packet"] = rp
spec.loader.exec_module(rp)


def test_every_active_and_proposed_rule_has_a_row_on_the_answer_sheet() -> None:
    rows = rp.rules_all()
    keys = {r[0] for r in rows}
    assert {r.key for r in load_dataset().rules} <= keys
    assert {"EU-DEVICE-NAME@1.0", "EU-PACKAGE-CONTENTS@1.0", "EU-CUSTOM-MADE@1.0"} <= keys
    sheet = rp.answer_sheet(rows)
    assert all(key in sheet for key in keys) and sheet.count("proposed (not active)") == len(
        [r for r in rows if r[3].startswith("proposed")]
    )


def test_ai_written_wording_is_marked_as_never_reviewed() -> None:
    text = rp.wording()
    greek = [line for line in text.splitlines() if "el (Greek" in line]
    assert greek and all("AI-written, no human review" in line for line in greek)
    custom = [line for line in text.splitlines() if line.startswith("| CUSTOM_MADE_DEVICE")]
    assert len(custom) == 3 and all("DRAFT_PENDING_REVIEW" in line for line in custom)


def test_the_packet_does_not_claim_an_independent_review_has_happened() -> None:
    assert "This is the first review by someone outside" in rp.README
    assert "not an independent RA" in (REPO_ROOT / "docs" / "citation-review.md").read_text("utf-8")


def test_html_conversion_drops_raw_tags_and_keeps_tables() -> None:
    html = rp.to_html(
        "<details>\n<summary>Full text</summary>\n\n| a | b |\n|---|---|\n| 1 | 2 |\n</details>"
    )
    assert "&lt;details" not in html and "<summary" not in html and "<table>" in html
    assert "<b>Full text</b>" in html
