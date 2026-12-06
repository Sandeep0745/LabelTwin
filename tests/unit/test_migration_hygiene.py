"""Alembic autogenerate reproducibly emits two bugs (CLAUDE.md §8); catch them everywhere."""

import re
from pathlib import Path

import pytest

VERSIONS = Path(__file__).resolve().parents[2] / "migrations" / "versions"
PITFALLS = {
    r"astext_type=Text\(\)": "bare Text() raises NameError; use sa.Text()",
    r"server_default=sa\.text\('[01]'\)": "boolean default breaks PostgreSQL; use sa.false()",
}


@pytest.mark.parametrize("path", sorted(VERSIONS.glob("*.py")), ids=lambda p: p.name)
def test_migration_has_no_known_autogenerate_pitfalls(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    found = [msg for pattern, msg in PITFALLS.items() if re.search(pattern, text)]
    assert found == []
