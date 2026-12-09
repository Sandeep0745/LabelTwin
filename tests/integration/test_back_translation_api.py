"""FR-65 (ADR-035): back-translation through the API. Engineers and RAs request it; anyone signed
in reads it. It records the answer and one ledger event, and never changes the library or a label.
Offline (test settings) it replays the recorded Gemini answer for the German SINGLE_USE text
(labelled RECORDED, ADR-040) and HAND-WRITTEN fixtures labelled FIXTURE for the others."""

from sqlalchemy import select

from labeltwin_api.db import models as m
from tests.integration.conftest import Env

POST = "/api/v1/translations/back-translate"
LIST = "/api/v1/translations/back-translations"


def back(e: Env, key: str, lang: str) -> object:
    return e.c.post(POST, json={"phrase_key": key, "language": lang})


def test_sign_in_and_roles(env: Env) -> None:
    assert env.c.get(LIST).status_code == 401
    env.as_user("auditor")
    assert env.c.get(LIST).status_code == 200
    r = env.c.post(POST, json={"phrase_key": "SINGLE_USE", "language": "fr"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "ROLE_DENIED"


def test_good_back_translation_is_recorded_and_changes_nothing(env: Env) -> None:
    env.as_user("engineer")
    before = env.c.get("/api/v1/translations/library").json()["matrix"]
    r = env.c.post(POST, json={"phrase_key": "SINGLE_USE", "language": "de"})
    assert r.status_code == 201, r.text
    b = r.json()
    assert b["provider_kind"] == "RECORDED" and b["model"] == "gemini-2.5-flash"
    assert b["decision"] == "OK"
    assert b["source_text"] == "Nur zum Einmalgebrauch. Nicht wiederverwenden."
    assert b["english_text"] == "Single use only. Do not re-use."
    assert b["comparison"]["verdict"] == "NO_DIFFERENCE_FOUND"
    assert b["stale"] is False and b["prompt_version"].startswith("back-translation-")
    assert b["created_by"] == "Test engineer"  # display name, as on the other screens
    with env.db() as s:
        events = s.scalars(
            select(m.AuditEvent.event_type).where(
                m.AuditEvent.entity_ref == f"back-translation:{b['id']}"
            )
        ).all()
    assert events == ["BACK_TRANSLATION_RECORDED"]
    assert env.c.get("/api/v1/translations/library").json()["matrix"] == before


def test_a_dropped_negation_goes_to_review(env: Env) -> None:
    """The French fixture is deliberately bad (it drops 'not'): the check must say so."""
    env.as_user("ra")
    b = env.c.post(POST, json={"phrase_key": "SINGLE_USE", "language": "fr"}).json()
    assert b["provider_kind"] == "FIXTURE"
    assert b["comparison"]["verdict"] == "REVIEW"
    assert "NEGATION_LOST" in {f["check_id"] for f in b["comparison"]["findings"]}


def test_no_fixture_means_no_proposal(env: Env) -> None:
    env.as_user("engineer")
    b = env.c.post(POST, json={"phrase_key": "LOT_LABEL", "language": "de"}).json()
    assert b["provider_kind"] == "NULL" and b["decision"] == "ABSTAINED"
    assert b["comparison"] is None


def test_listing_marks_results_for_changed_text_as_stale(env: Env) -> None:
    """After a new wording is adopted (FR-64), an older back-translation no longer describes the
    text in effect and is marked stale."""
    env.as_user("engineer")
    first = env.c.post(POST, json={"phrase_key": "SINGLE_USE", "language": "fr"}).json()
    d = env.c.post(
        "/api/v1/phrase-drafts", json={"phrase_key": "SINGLE_USE", "language": "fr"}
    ).json()
    assert env.c.post(f"/api/v1/phrase-drafts/{d['id']}/adopt", json={}).status_code == 200
    rows = env.c.get(LIST, params={"phrase_key": "SINGLE_USE", "language": "fr"}).json()
    row = next(x for x in rows["back_translations"] if x["id"] == first["id"])
    assert row["stale"] is True
    assert rows["current"]["SINGLE_USE"]["fr"]["status"] == "DRAFT_PENDING_REVIEW"


def test_bad_input(env: Env) -> None:
    env.as_user("engineer")
    assert env.c.post(POST, json={"phrase_key": "NOPE", "language": "de"}).status_code == 404
    r = env.c.post(POST, json={"phrase_key": "SINGLE_USE", "language": "en"})
    assert r.status_code == 422
    r = env.c.post(POST, json={"phrase_key": "RX_ONLY", "language": "de"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "NO_TEXT"
    assert (
        env.c.post(POST, json={"phrase_key": "SINGLE_USE", "language": "fr", "x": 1}).status_code
        == 422
    )
