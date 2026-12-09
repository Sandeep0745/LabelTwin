"""FR-64 (ADR-034): the wording assistant, end to end through the API.

AI drafts a wording for one library phrase in one language, grounded on the saved clause its rules
cite. Fixed checks run on the answer. A person may adopt a candidate that passed: it enters the
library as a DRAFT, so every label using it fails verification and the release gate. A second
person, an RA, approves it; only then can labels use it. Withdrawing restores the file's text.
Offline (the test settings), the provider replays HAND-WRITTEN fixtures labelled FIXTURE."""

from typing import Any

import pytest
from sqlalchemy import select

from labeltwin_api.db import models as m
from tests.integration.conftest import Env

pytestmark = pytest.mark.usefixtures("no_recordings")
BASE = "/api/v1/phrase-drafts"
EU_FR = "CVC-7020-20-1L:unit:EU-fr"


def request(e: Env, key: str, lang: str, **kw: Any) -> Any:
    return e.c.post(BASE, json={"phrase_key": key, "language": lang, **kw})


def effective(e: Env, key: str, lang: str) -> dict[str, Any] | None:
    phrases = {p["key"]: p for p in e.c.get(BASE).json()["phrases"]}
    return phrases[key]["translations"].get(lang)


def blocking(e: Env, vid: str) -> set[str]:
    rid = e.c.post("/api/v1/labels/draft", json={"variant_id": vid}).json()["revision_id"]
    v = e.c.post(f"/api/v1/labels/{rid}/verify").json()
    return {f["check_id"] for f in v["findings"] if f["severity"] == "blocking"}


def events(e: Env, draft_id: str) -> list[str]:
    with e.db() as s:
        return list(
            s.scalars(
                select(m.AuditEvent.event_type)
                .where(m.AuditEvent.entity_ref == f"phrase-draft:{draft_id}")
                .order_by(m.AuditEvent.seq)
            )
        )


def test_sign_in_and_roles(env: Env) -> None:
    assert env.c.get(BASE).status_code == 401
    env.as_user("qa")
    assert env.c.get(BASE).status_code == 200  # anyone signed in may read
    r = request(env, "SINGLE_USE", "fr")
    assert r.status_code == 403 and r.json()["error"]["code"] == "ROLE_DENIED"


def test_request_is_grounded_checked_and_labelled_fixture(env: Env) -> None:
    env.as_user("engineer")
    r = request(env, "MR_CONDITIONAL_STATEMENT", "de", note="German label planned")
    assert r.status_code == 201, r.text
    d = r.json()
    assert d["provider_kind"] == "FIXTURE" and d["decision"] == "NEEDS_REVIEW"
    assert d["status"] == "PROPOSED"
    assert d["proposed_text"].startswith("MR Conditional")
    refs = [g["ref"] for g in d["grounding"]]
    assert refs == ["data/sources/fda-mr-guidance-2023.json#MR Conditional"]
    assert d["current"] is None  # no German text today: a translation gap
    assert d["prompt_version"].startswith("phrase-draft-") and d["prompt_hash"]
    assert "translation_check" in d  # FR-47 consistency findings, advisory
    assert events(env, d["id"]) == ["PHRASE_DRAFT_REQUESTED"]
    assert effective(env, "MR_CONDITIONAL_STATEMENT", "de") is None  # nothing changed yet


def test_rejected_candidate_cannot_be_adopted(env: Env) -> None:
    env.as_user("engineer")
    d = request(env, "STERILE_EO", "fr").json()
    assert d["decision"] == "REJECTED"
    assert {"FORBIDDEN_CLAIM", "QUOTE_NOT_IN_SOURCE"} <= {f["code"] for f in d["findings"]}
    r = env.c.post(f"{BASE}/{d['id']}/adopt", json={})
    assert r.status_code == 409 and r.json()["error"]["code"] == "NOT_ADOPTABLE"
    assert env.c.post(f"{BASE}/{d['id']}/dismiss", json={"reason": "bad"}).status_code == 200
    assert events(env, d["id"]) == ["PHRASE_DRAFT_REQUESTED", "PHRASE_DRAFT_DISMISSED"]


def test_full_loop_adopt_blocks_labels_until_ra_approves(env: Env) -> None:
    env.as_user("engineer")
    assert "UNAPPROVED_PHRASE" not in blocking(env, EU_FR)
    d = request(env, "SINGLE_USE", "fr").json()
    assert d["decision"] == "NEEDS_REVIEW" and d["current"]["status"] == "APPROVED_FOR_DEMO"
    d2 = request(env, "SINGLE_USE", "fr").json()  # a rival candidate, requested before adoption

    adopted = env.c.post(f"{BASE}/{d['id']}/adopt", json={})
    assert adopted.status_code == 200, adopted.text
    a = adopted.json()
    assert a["status"] == "ADOPTED" and a["adopted_text"] == d["proposed_text"]
    now = effective(env, "SINGLE_USE", "fr")
    assert now is not None
    assert now["status"] == "DRAFT_PENDING_REVIEW" and now["text"] == d["proposed_text"]
    assert now["draft_id"] == d["id"]
    # the draft wording blocks every label that uses it
    assert "UNAPPROVED_PHRASE" in blocking(env, EU_FR)
    lib = env.c.get("/api/v1/translations/library").json()
    assert lib["matrix"]["SINGLE_USE"]["fr"] == "DRAFT_PENDING_REVIEW"

    # a second adoption of the same phrase and language waits for this one
    r = env.c.post(f"{BASE}/{d2['id']}/adopt", json={})
    assert r.status_code == 409 and r.json()["error"]["code"] == "ALREADY_ADOPTED"

    # only an RA approves, bound to the exact adopted text
    assert env.c.post(f"{BASE}/{d['id']}/approve", json={}).status_code == 403
    env.as_user("ra")
    stale = env.c.post(
        f"{BASE}/{d['id']}/approve",
        json={"reason": "ok", "text_sha256": "sha256:" + "0" * 64},
    )
    assert stale.status_code == 409 and stale.json()["error"]["code"] == "STALE_TEXT"
    ok = env.c.post(
        f"{BASE}/{d['id']}/approve", json={"reason": "ok", "text_sha256": a["adopted_text_sha256"]}
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()["status"] == "APPROVED"
    now = effective(env, "SINGLE_USE", "fr")
    assert now is not None and now["status"] == "APPROVED_FOR_DEMO"
    assert now["reviewed_by"] == "Test ra" and now["reviewer_kind"] == "human"
    env.as_user("engineer")
    assert "UNAPPROVED_PHRASE" not in blocking(env, EU_FR)

    # withdrawing puts the file's text back
    env.as_user("ra")
    w = env.c.post(f"{BASE}/{d['id']}/withdraw", json={"reason": "back to the reviewed text"})
    assert w.status_code == 200 and w.json()["status"] == "WITHDRAWN"
    now = effective(env, "SINGLE_USE", "fr")
    assert now is not None and now["text"] == "À usage unique. Ne pas réutiliser."
    assert now["draft_id"] is None
    assert events(env, d["id"]) == [
        "PHRASE_DRAFT_REQUESTED",
        "PHRASE_DRAFT_ADOPTED",
        "PHRASE_DRAFT_APPROVED",
        "PHRASE_DRAFT_WITHDRAWN",
    ]


def test_the_adopter_cannot_approve(env: Env) -> None:
    env.as_user("ra")
    d = request(env, "MR_CONDITIONAL_STATEMENT", "de").json()
    a = env.c.post(f"{BASE}/{d['id']}/adopt", json={}).json()
    r = env.c.post(
        f"{BASE}/{d['id']}/approve",
        json={"reason": "mine", "text_sha256": a["adopted_text_sha256"]},
    )
    assert r.status_code == 409 and r.json()["error"]["code"] == "SAME_PERSON"


def test_an_edit_before_adoption_passes_the_same_checks(env: Env) -> None:
    env.as_user("engineer")
    d = request(env, "SINGLE_USE", "fr").json()
    bad = env.c.post(f"{BASE}/{d['id']}/adopt", json={"text": "Stérile garanti."})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "TEXT_REJECTED"
    good = env.c.post(f"{BASE}/{d['id']}/adopt", json={"text": "Usage unique. Ne pas réutiliser."})
    assert good.status_code == 200
    assert good.json()["adopted_text"] == "Usage unique. Ne pas réutiliser."
    assert good.json()["edited"] is True


def test_unknown_phrase_and_bad_input(env: Env) -> None:
    env.as_user("engineer")
    assert request(env, "NOPE", "de").status_code == 404
    assert request(env, "SINGLE_USE", "xx1").status_code == 422
    assert request(env, "SINGLE_USE", "fr", extra=1).status_code == 422
    assert env.c.post(f"{BASE}/pd-missing/adopt", json={}).status_code == 404
