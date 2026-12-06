"""FR-47 (ADR-031): translation check through the API. Signed-in users only; read-only (nothing
stored, no ledger event); glossary marked AI-provisional in every answer."""

from typing import Any

from sqlalchemy import func, select

from labeltwin_api.db import models as m
from tests.integration.conftest import Env

BASE = "/api/v1/translations"


def codes(body: dict[str, Any]) -> set[tuple[str, str | None, str]]:
    return {(f["check_id"], f["language"], f["item"]) for f in body["findings"]}


def ledger_size(e: Env) -> int:
    with e.db() as s:
        return int(s.scalar(select(func.count()).select_from(m.AuditEvent)) or 0)


def test_sign_in_required(env: Env) -> None:
    assert env.c.get(f"{BASE}/library").status_code == 401
    assert env.c.get(f"{BASE}/label-set", params={"sku": "CVC-7020-20-1L"}).status_code == 401
    r = env.c.post(
        f"{BASE}/check-candidate", json={"phrase_key": "RX_ONLY", "language": "de", "text": "x"}
    )
    assert r.status_code == 401


def test_library_coverage(env: Env) -> None:
    env.as_user("auditor")
    before = ledger_size(env)
    r = env.c.get(f"{BASE}/library")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["verdict"] == "SELECTED_CHECKS_PASSED", body["findings"]
    assert body["matrix"]["RX_ONLY"]["de"] == "NOT_TRANSLATED"
    assert body["needed"]["SINGLE_USE"] == ["de", "en", "fr"]
    assert body["glossary"]["reviewer_kind"] == "ai_provisional"
    assert "not a translation approval" in body["notice"]
    assert ledger_size(env) == before  # read-only


def test_label_set_for_eu(env: Env) -> None:
    env.as_user("engineer")
    r = env.c.get(
        f"{BASE}/label-set", params={"sku": "CVC-7020-20-1L", "pack_level": "unit", "market": "EU"}
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["languages"] == ["en", "de", "fr"]
    assert body["verdict"] == "REVIEW_REQUIRED"
    assert codes(body) == {("GLOSSARY_TERM_MISSING", "fr", "DEVICE_IDENTIFICATION")}
    row = next(x for x in body["rows"] if x["element_key"] == "SINGLE_USE_STATEMENT")
    assert row["texts"]["de"] == "Nur zum Einmalgebrauch. Nicht wiederverwenden."
    assert body["change_id"] is None and body["requirements_as_of"]


def test_label_set_for_a_one_language_market(env: Env) -> None:
    env.as_user("engineer")
    r = env.c.get(f"{BASE}/label-set", params={"sku": "CVC-7020-20-1L", "market": "US"})
    assert r.status_code == 200, r.text
    assert {f["check_id"] for f in r.json()["findings"]} == {"SINGLE_LANGUAGE"}


def test_label_set_bad_requests(env: Env) -> None:
    env.as_user("engineer")
    assert env.c.get(f"{BASE}/label-set", params={"sku": "NOPE"}).status_code == 404
    bad_market = env.c.get(f"{BASE}/label-set", params={"sku": "CVC-7020-20-1L", "market": "JP"})
    assert bad_market.status_code == 422
    missing_change = env.c.get(
        f"{BASE}/label-set", params={"sku": "CVC-7020-20-1L", "change_id": "chg-nope"}
    )
    assert missing_change.status_code == 404


def test_candidate(env: Env) -> None:
    env.as_user("engineer")
    before = ledger_size(env)
    good = env.c.post(
        f"{BASE}/check-candidate",
        json={
            "phrase_key": "STERILE_EO",
            "language": "de",
            "text": "Steril. Sterilisiert mit Ethylenoxid.",
        },
    )
    assert good.status_code == 200, good.text
    assert good.json()["verdict"] == "SELECTED_CHECKS_PASSED"
    assert good.json()["source_text"] == "Sterile. Sterilized using ethylene oxide."
    bad = env.c.post(
        f"{BASE}/check-candidate",
        json={"phrase_key": "STERILE_EO", "language": "fr", "text": "Stérile. Stérilisé."},
    )
    assert bad.json()["verdict"] == "REVIEW_REQUIRED"
    assert ("GLOSSARY_TERM_MISSING", "fr", "STERILE_EO") in codes(bad.json())
    unknown = env.c.post(
        f"{BASE}/check-candidate", json={"phrase_key": "NOPE", "language": "de", "text": "x"}
    )
    assert unknown.status_code == 404
    english = env.c.post(
        f"{BASE}/check-candidate", json={"phrase_key": "RX_ONLY", "language": "en", "text": "x"}
    )
    assert english.status_code == 422
    assert ledger_size(env) == before
