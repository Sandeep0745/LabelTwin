"""architecture.md §3: core packages must stay free of web, DB and HTTP imports."""

import ast
from pathlib import Path

CORE = Path(__file__).resolve().parents[2] / "packages" / "labeltwin"
FORBIDDEN = {"fastapi", "starlette", "sqlalchemy", "alembic", "httpx", "requests", "labeltwin_api"}


def test_core_has_no_forbidden_imports() -> None:
    violations = []
    for path in CORE.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            for name in names:
                if name.split(".")[0] in FORBIDDEN:
                    violations.append(f"{path.relative_to(CORE)}: {name}")
    assert violations == []


def test_domain_is_a_leaf() -> None:
    """architecture.md §3: domain imports nothing else from the core."""
    violations = []
    for path in (CORE / "domain").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                parts = node.module.split(".")
                if parts[0] == "labeltwin" and len(parts) > 1 and parts[1] != "domain":
                    violations.append(f"domain/{path.name}: {node.module}")
    assert violations == []
