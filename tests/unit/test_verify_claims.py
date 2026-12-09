"""Every headline number in docs/EVIDENCE.md matches the committed file it comes from."""

import importlib.util
import sys

from labeltwin_api.config import REPO_ROOT


def test_every_published_claim_matches_its_file() -> None:
    spec = importlib.util.spec_from_file_location(
        "verify_claims", REPO_ROOT / "scripts" / "verify_claims.py"
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules["verify_claims"] = mod
    spec.loader.exec_module(mod)
    assert mod.main() == 0


def test_the_evidence_index_names_the_same_author_weakness_and_the_self_score() -> None:
    text = (REPO_ROOT / "docs" / "EVIDENCE.md").read_text("utf-8")
    assert "Most accuracy numbers are scored against keys the team wrote" in text
    assert "57.5 / 70 = 82%" in text and "withdrawn" in text
