"""FR-74: the safety notice is identical in PROJECT.md §0, the API and the web UI."""

import re

from labeltwin_api.config import REPO_ROOT, SAFETY_NOTICE


def test_api_notice_matches_project_spec() -> None:
    spec = (REPO_ROOT / "PROJECT.md").read_text(encoding="utf-8")
    assert SAFETY_NOTICE in spec


def test_web_banner_matches_api_notice() -> None:
    tsx = (REPO_ROOT / "apps/web/src/components/SafetyBanner.tsx").read_text(encoding="utf-8")
    block = tsx.split("export const SAFETY_NOTICE =", 1)[1].split("\n\n", 1)[0]
    web_notice = "".join(re.findall(r"'([^']*)'", block))
    assert web_notice == SAFETY_NOTICE
