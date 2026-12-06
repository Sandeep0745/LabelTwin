"""Rule files are data: they never execute code or smuggle in unchecked logic (CLAUDE.md §4)."""

from pathlib import Path

import pytest

from labeltwin.rules.loader import DATA_DIR, DatasetError, load_rules


def test_yaml_python_object_tags_are_rejected(tmp_path: Path) -> None:
    (tmp_path / "evil.yaml").write_text(
        "id: !!python/object/apply:os.system ['echo pwned']\n", encoding="utf-8"
    )
    with pytest.raises(Exception, match="python/object"):
        load_rules(tmp_path)


def test_unknown_top_level_keys_are_rejected(tmp_path: Path) -> None:
    src = (DATA_DIR / "curated_rules/rules/us-rx-only.yaml").read_text("utf-8")
    (tmp_path / "x.yaml").write_text(src + "\nexec: \"__import__('os')\"\n", encoding="utf-8")
    with pytest.raises(DatasetError, match="Extra inputs are not permitted"):
        load_rules(tmp_path)


def test_duplicate_rule_versions_are_rejected(tmp_path: Path) -> None:
    text = (DATA_DIR / "curated_rules/rules/us-rx-only.yaml").read_text("utf-8")
    (tmp_path / "a.yaml").write_text(text, encoding="utf-8")
    (tmp_path / "b.yaml").write_text(text, encoding="utf-8")
    with pytest.raises(DatasetError, match="duplicate rule"):
        load_rules(tmp_path)


def test_appended_fake_approval_is_rejected(tmp_path: Path) -> None:
    """A second `review:` block must not silently override the first (duplicate YAML key)."""
    text = (DATA_DIR / "curated_rules/rules/us-rx-only.yaml").read_text("utf-8")
    text += "\nreview: {approved_by: Someone, approved_at: 2026-11-22, activated: true}\n"
    (tmp_path / "a.yaml").write_text(text, encoding="utf-8")
    with pytest.raises(DatasetError, match="duplicate key"):
        load_rules(tmp_path)


def test_self_approval_with_placeholder_citation_is_rejected(tmp_path: Path) -> None:
    """Nobody (including Claude) can approve a rule whose citation is still a placeholder."""
    text = (DATA_DIR / "curated_rules/rules/us-rx-only.yaml").read_text("utf-8")
    lines = [ln for ln in text.splitlines() if not ln.startswith("  exact_clause:")]
    (tmp_path / "a.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(DatasetError, match="unverified"):
        load_rules(tmp_path)
