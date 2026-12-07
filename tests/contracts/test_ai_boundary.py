"""I-4 / FR-61 / CLAUDE.md §4 (AI is advisory, never in the release path), checked structurally:
the AI packages and the API services that run AI import nothing that signs, releases, commits a
change or edits rules. A new import that crosses this line fails here and needs an ADR.

"AI assists interpretation; deterministic engineering and human authorization control release."
"""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AI_CORE = sorted((ROOT / "packages" / "labeltwin" / "ai").glob("*.py"))
AI_SERVICES = [
    ROOT / "apps" / "api" / "labeltwin_api" / "services" / f"{n}.py"
    for n in ("aodcl", "label_prompts", "phrase_drafts", "translation", "back_translation")
]
AI_ROUTES = [
    ROOT / "apps" / "api" / "labeltwin_api" / "routes" / f"{n}.py"
    for n in ("ai", "label_prompts", "phrase_drafts", "translations")
]

FORBIDDEN_MODULES = (
    "labeltwin.governance",  # gate, ledger, state machine
    "labeltwin.compiler.changes",  # apply_change
    "labeltwin_api.services.labels",  # release
    "labeltwin_api.services.changes",  # commit
    "labeltwin_api.idempotency",  # only release/sign/commit use it
)
# The one governance helper AI routes may use: error mapping, no state change.
ALLOWED_FROM_GOVERNANCE = {"guard"}
AI_PREFIXES = ("/api/v1/ai", "/api/v1/label-prompts", "/api/v1/phrase-drafts")


def _imports(path: Path) -> list[tuple[str, set[str]]]:
    out = []
    for node in ast.walk(ast.parse(path.read_text("utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module:
            out.append((node.module, {a.name for a in node.names}))
        elif isinstance(node, ast.Import):
            out.extend((a.name, set()) for a in node.names)
    return out


def test_ai_modules_exist() -> None:
    assert AI_CORE and all(p.is_file() for p in AI_SERVICES + AI_ROUTES)


def test_ai_code_imports_nothing_that_signs_releases_or_commits() -> None:
    bad = []
    for path in AI_CORE + AI_SERVICES + AI_ROUTES:
        for module, names in _imports(path):
            if module.startswith(FORBIDDEN_MODULES):
                bad.append(f"{path.relative_to(ROOT)}: {module}")
            if module == "labeltwin_api.services.governance" and names - ALLOWED_FROM_GOVERNANCE:
                bad.append(f"{path.relative_to(ROOT)}: governance {sorted(names)}")
    assert bad == []


def test_ai_routes_have_no_activate_sign_or_release_endpoint() -> None:
    from labeltwin_api.main import create_app

    # Included routers do not expose .path on app.routes; the OpenAPI schema lists every route.
    ai_paths = [p for p in create_app().openapi()["paths"] if p.startswith(AI_PREFIXES)]
    assert ai_paths
    for word in ("activate", "release", "sign", "commit", "decision"):
        assert not [p for p in ai_paths if word in p], word
