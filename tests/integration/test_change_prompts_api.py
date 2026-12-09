"""FR-69 (ADR-042, ADR-043): a product change in plain words, through the API.

The sentence is read into a proposal. Only a person simulates, commits and drafts, as always.
Wording that does not exist yet blocks the commit until an RA approved it: radiation and steam
sterilisation go the whole way here, with the saved Gemini answers (RECORDED, no network)."""

import json
from typing import Any

import pymupdf
import pytest
from scripts.everyday_changes import load_cases
from sqlalchemy import func, select

from labeltwin.ai.provider import ProviderResult
from labeltwin.rules.loader import load_dataset
from labeltwin.verification.symbol_image import SymbolFinder
from labeltwin_api.config import Settings
from labeltwin_api.db import models as m
from labeltwin_api.services import phrase_drafts
from tests.conftest import idem
from tests.integration.conftest import Env

BASE = "/api/v1/change-prompts"
SHELF = "The 20 cm triple lumen catheter now has a shelf life of 30 months"
RADIATION = "All catheters are sterilised by irradiation from now on"


def ask(e: Env, text: str) -> dict[str, Any]:
    r = e.c.post(BASE, json={"text": text})
    assert r.status_code == 201, r.text
    return dict(r.json())


def simulate(e: Env, p: dict[str, Any], **kw: Any) -> Any:
    body = {"product_id": p["product_id"], "change": p["change"], "prompt_id": p["id"], **kw}
    return e.c.post("/api/v1/changes/simulate", json=body)


def commit(e: Env, change_id: str) -> Any:
    return e.c.post(f"/api/v1/changes/{change_id}/commit", headers=idem())


def count(e: Env, table: Any) -> int:
    with e.db() as s:
        return s.scalar(select(func.count()).select_from(table)) or 0


def events(e: Env, prompt_id: str) -> list[str]:
    with e.db() as s:
        return list(
            s.scalars(
                select(m.AuditEvent.event_type)
                .where(m.AuditEvent.entity_ref == f"change-prompt:{prompt_id}")
                .order_by(m.AuditEvent.seq)
            )
        )


def test_sign_in_and_roles(env: Env) -> None:
    assert env.c.get(BASE).status_code == 401
    env.as_user("qa")
    assert env.c.get(BASE).status_code == 200
    r = env.c.post(BASE, json={"text": SHELF})
    assert r.status_code == 403 and r.json()["error"]["code"] == "ROLE_DENIED"
    env.as_user("ra")
    assert ask(env, SHELF)["decision"] == "PROPOSED"
    assert env.c.post(BASE, json={"text": "  "}).status_code == 422


def test_a_person_confirms_and_every_affected_label_is_drafted(env: Env) -> None:
    env.as_user("engineer")
    p = ask(env, SHELF)
    (row,) = p["rows"]
    assert row["before"] == {"CVC-7020-20-3L": 24} and row["after"] == 30
    assert p["provider_kind"] == "NULL"  # AI off and nothing recorded: the fixed reading alone
    assert count(env, m.ChangeRequest) == 0

    r = simulate(env, p)
    assert r.status_code == 201, r.text
    impact = r.json()
    assert impact["affected"] and impact["missing_wording"] == []
    assert count(env, m.EcoRecord) == 0  # still nothing committed
    assert events(env, p["id"]) == ["CHANGE_PROMPT_READ", "CHANGE_PROMPT_USED"]
    assert env.c.get(BASE).json()["prompts"][0]["change_id"] == impact["change_id"]

    assert commit(env, impact["change_id"]).status_code == 200
    d = env.c.post(f"/api/v1/changes/{impact['change_id']}/draft-labels")
    assert d.status_code == 201, d.text
    drafted = d.json()["revisions"]
    assert {x["variant_id"] for x in drafted} == {v["variant_id"] for v in impact["affected"]}
    assert all(x["artifact_hash"] and x["blocked_reason"] is None for x in drafted)

    # the old proposal no longer fits the facts in effect; the same sentence is now "already so"
    stale = simulate(env, p)
    assert stale.status_code == 409 and stale.json()["error"]["code"] == "PROMPT_OUTDATED"
    assert ask(env, SHELF)["decision"] == "NO_CHANGE"


def test_only_the_proposed_change_can_be_simulated_from_it(env: Env) -> None:
    env.as_user("engineer")
    p = ask(env, SHELF)
    other = {**p["change"], "set": {"shelf_life_months": 60}}
    r = simulate(env, p, change=other)
    assert r.status_code == 409 and r.json()["error"]["code"] == "PROMPT_MISMATCH"
    assert simulate(env, p, prompt_id="cp-nope").status_code == 404
    unclear = ask(env, "Shelf life goes up by 6 months")
    assert unclear["change"] is None
    r = simulate(env, {**p, "id": unclear["id"]})
    assert r.status_code == 409 and r.json()["error"]["code"] == "PROMPT_MISMATCH"
    assert count(env, m.ChangeRequest) == 0


def test_reading_and_simulating_the_locked_sentences_commits_nothing(env: Env) -> None:
    env.as_user("engineer")
    before = count(env, m.LabelRevision)
    for case in load_cases():
        assert simulate(env, ask(env, case.text)).status_code == 201, case.id
    assert count(env, m.EcoRecord) == 0 and count(env, m.LabelRevision) == before
    with env.db() as s:
        assert set(s.scalars(select(m.ChangeRequest.status))) == {"SIMULATED"}


class HandWritten:
    """Stands in for the model; not a model output."""

    def __init__(self, text: str) -> None:
        self.text = text

    def propose(self, task_id: str, prompt: str) -> ProviderResult:
        answer = {"text": self.text, "rationale": "", "source_quote": "", "abstain": False}
        return ProviderResult(json.dumps(answer), "FIXTURE", "test", None)


def draft(e: Env, key: str, lang: str, text: str) -> dict[str, Any]:
    with e.db() as s:
        ds = phrase_drafts.with_overlay(s, load_dataset())
        user = s.get(m.User, "engineer")
        assert user is not None
        return phrase_drafts.request(
            s, ds, Settings(app_env="test"), user, key, lang, "", HandWritten(text)
        )


def approve_recorded_wording(e: Env, key: str, lang: str) -> None:
    """Request, adopt and approve through the app; the text is the saved Gemini answer."""
    e.as_user("engineer")
    r = e.c.post("/api/v1/phrase-drafts", json={"phrase_key": key, "language": lang})
    assert r.status_code == 201, r.text
    d = r.json()
    assert (d["provider_kind"], d["decision"]) == ("RECORDED", "NEEDS_REVIEW"), d["findings"]
    a = e.c.post(f"/api/v1/phrase-drafts/{d['id']}/adopt", json={})
    assert a.status_code == 200, a.text
    e.as_user("ra")
    body = {"reason": "checked", "text_sha256": a.json()["adopted_text_sha256"]}
    assert e.c.post(f"/api/v1/phrase-drafts/{d['id']}/approve", json=body).status_code == 200
    e.as_user("engineer")


@pytest.mark.parametrize(
    ("sentence", "key", "german"),
    [
        (RADIATION, "STERILE_R", "Bestrahlung"),
        ("The 20 cm single lumen catheter is sterilised with steam now", "STERILE_STEAM", "Dampf"),
    ],
)
def test_a_new_sterilisation_method_end_to_end(
    env: Env, sentence: str, key: str, german: str
) -> None:
    env.as_user("engineer")
    p = ask(env, sentence)
    first = simulate(env, p).json()
    missing = {w["language"]: w for w in first["missing_wording"]}
    assert list(missing) == ["en", "de", "fr"] and missing["de"]["needs_english_first"]
    r = commit(env, first["change_id"])
    assert r.status_code == 409 and r.json()["error"]["code"] == "WORDING_MISSING"
    assert count(env, m.EcoRecord) == 0

    # a translation waits for the approved English text
    r = env.c.post("/api/v1/phrase-drafts", json={"phrase_key": key, "language": "de"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "NO_ENGLISH_TEXT"
    for lang in ("en", "de", "fr"):
        approve_recorded_wording(env, key, lang)

    again = simulate(env, p).json()  # the same proposal, now with wording
    assert again["missing_wording"] == []
    assert commit(env, again["change_id"]).status_code == 200
    revs = env.c.post(f"/api/v1/changes/{again['change_id']}/draft-labels").json()["revisions"]
    assert len(revs) == len(again["affected"])
    for rev in revs:
        v = env.c.post(f"/api/v1/labels/{rev['revision_id']}/verify").json()
        assert [f for f in v["findings"] if f["severity"] == "blocking"] == [], rev["variant_id"]
        pdf = env.c.get(f"/api/v1/labels/{rev['revision_id']}/artwork?format=pdf").content
        with pymupdf.open(stream=pdf, filetype="pdf") as doc:
            finder = SymbolFinder(doc[0])
            assert len(finder.find(key)) == 1 and finder.find("STERILE_EO") == []
            if rev["variant_id"].endswith("EU-de"):
                assert german in doc[0].get_text()


@pytest.mark.parametrize(
    ("key", "text"),
    [
        ("STERILE_R", "Sterile. Sterilized using ethylene oxide."),
        ("STERILE_R", "Sterile."),
        ("STERILE_STEAM", "Sterile. Sterilized using steam and irradiation."),
    ],
)
def test_wording_that_names_the_wrong_method_is_rejected(env: Env, key: str, text: str) -> None:
    d = draft(env, key, "en", text)
    assert d["decision"] == "REJECTED"
    assert "WRONG_METHOD" in {f["code"] for f in d["findings"]}
