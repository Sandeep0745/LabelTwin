"""FR-76 (ADR-045): one request goes through every agent and stops for a person each time."""

from typing import Any

import pytest
from sqlalchemy import func, select

from labeltwin_api.db import models as m
from labeltwin_api.services import agent_runs, layout_suggestions, ledger
from labeltwin_api.services import labels as lsvc
from tests.conftest import TEST_PASSWORD, idem
from tests.integration.conftest import Env
from tests.integration.test_change_prompts_api import RADIATION, SHELF

BASE = "/api/v1/agent-runs"


def start(e: Env, text: str, wish: str = "") -> dict[str, Any]:
    r = e.c.post(BASE, json={"text": text, "wish": wish})
    assert r.status_code == 201, r.text
    return dict(r.json())


def go(e: Env, run: dict[str, Any], **kw: Any) -> Any:
    return e.c.post(f"{BASE}/{run['id']}/continue", json={"stage": run["stage"], **kw})


def ok(e: Env, run: dict[str, Any], **kw: Any) -> dict[str, Any]:
    r = go(e, run, **kw)
    assert r.status_code == 200, r.text
    return dict(r.json())


def count(e: Env, table: Any) -> int:
    with e.db() as s:
        return s.scalar(select(func.count()).select_from(table)) or 0


def drafted(e: Env, change_id: str) -> int:
    with e.db() as s:
        q = select(func.count()).where(m.LabelRevision.change_request_id == change_id)
        return s.scalar(q) or 0


def accepted(run: dict[str, Any]) -> int:
    return int(next(o["no"] for o in reversed(run["layout"]["options"]) if o["accepted"]))


def test_only_an_engineer_starts_and_continues_a_run(env: Env) -> None:
    assert env.c.get(BASE).status_code == 401
    env.as_user("engineer")
    run = start(env, SHELF)
    for uid in ("ra", "qa"):
        env.as_user(uid)
        assert env.c.get(f"{BASE}/{run['id']}").status_code == 200
        assert env.c.post(BASE, json={"text": SHELF}).status_code == 403
        assert go(env, run).status_code == 403
    env.as_user("engineer")
    assert env.c.post(BASE, json={"text": " "}).status_code == 422
    assert env.c.get(f"{BASE}/run-nope").status_code == 404


def test_one_request_goes_through_every_step_and_stops_for_people(env: Env) -> None:
    env.as_user("engineer")
    run = start(env, SHELF, "Larger text, with the barcode on the right")
    assert run["stage"] == "WAITING_CONFIRM"
    assert [s["agent"] for s in run["steps"]] == ["impact", "writer"]
    assert run["not_started"] == ["designer", "checker", "audit"]
    assert count(env, m.EcoRecord) == 0 and drafted(env, run["change_id"]) == 0

    run = ok(env, run)
    assert run["stage"] == "WAITING_LAYOUT" and count(env, m.EcoRecord) == 1
    assert drafted(env, run["change_id"]) == 0  # nothing is drafted before a layout is picked
    r = go(env, run)
    assert r.status_code == 422 and r.json()["error"]["code"] == "LAYOUT_NEEDED"

    run = ok(env, run, option=accepted(run))
    assert run["stage"] == "WAITING_SIGNATURES" and run["not_started"] == []
    assert [s["agent"] for s in run["steps"]] == list(agent_runs.AGENTS)
    for s in run["steps"]:
        assert s["input"] and s["output"] and s["summary"] and s["by"]
    assert {s["result"] for s in run["steps"]} == {"PASSED"}
    assert run["steps"][2]["summary"].startswith("The engineer chose")
    with env.db() as s:
        affected = lsvc.impacted_variants(s, run["change_id"])
        picked = s.get(m.LayoutSuggestion, run["layout"]["id"])
        assert picked is not None and picked.used_revision_id in {
            x["revision_id"] for x in run["labels"]
        }
        assert ledger.verify(s).ok
    assert [x["variant_id"] for x in run["labels"]] == affected
    assert {x["status"] for x in run["labels"]} == {"PENDING_RA"}

    # no agent signed or released, and the engineer who ran it cannot either
    assert count(env, m.Approval) == 0
    rev = run["labels"][0]["revision_id"]
    detail = env.c.get(f"/api/v1/labels/{rev}").json()
    body = {
        "decision": "APPROVE",
        "reason": "checked against the source",
        "password": TEST_PASSWORD,
        "artifact_hash": detail["artifact_hash"],
    }
    assert (
        env.c.post(f"/api/v1/approvals/{rev}/decision", json=body, headers=idem()).status_code
        == 403
    )
    assert go(env, run).status_code == 422  # WAITING_SIGNATURES is not a stage it can continue

    env.as_user("ra")  # a person signs on their own screen, and the run shows it
    r = env.c.post(f"/api/v1/approvals/{rev}/decision", json=body, headers=idem())
    assert r.status_code in (200, 201), r.text
    seen = env.c.get(f"{BASE}/{run['id']}").json()["labels"][0]
    assert (seen["status"], seen["signed_by"]) == ("PENDING_QA", ["RA"])


def test_an_old_page_cannot_skip_or_repeat_a_step(env: Env) -> None:
    env.as_user("engineer")
    first = start(env, SHELF)
    r = go(env, {**first, "stage": "WAITING_LAYOUT"}, option=0)
    assert r.status_code == 409 and r.json()["error"]["code"] == "WRONG_STAGE"
    ok(env, first)
    r = go(env, first)
    assert r.status_code == 409 and r.json()["error"]["details"] == {"stage": "WAITING_LAYOUT"}
    assert count(env, m.EcoRecord) == 1


@pytest.mark.parametrize("text", ["Shelf life goes up by 6 months", "Please make a nice label"])
def test_an_unclear_request_stops_at_the_first_step(env: Env, text: str) -> None:
    env.as_user("engineer")
    run = start(env, text)
    assert run["stage"] == "STOPPED" and run["change_id"] is None
    (step,) = run["steps"]
    assert step["result"] == "STOPPED" and step["output"]
    assert count(env, m.ChangeRequest) == 0


def approve(e: Env, key: str, lang: str) -> None:
    with e.db() as s:
        (d,) = s.scalars(
            select(m.PhraseDraft).where(
                m.PhraseDraft.phrase_key == key, m.PhraseDraft.language == lang
            )
        )
    sha = e.c.post(f"/api/v1/phrase-drafts/{d.id}/adopt", json={}).json()["adopted_text_sha256"]
    e.as_user("ra")
    body = {"reason": "checked", "text_sha256": sha}
    assert e.c.post(f"/api/v1/phrase-drafts/{d.id}/approve", json=body).status_code == 200
    e.as_user("engineer")


def test_missing_wording_is_drafted_and_waits_for_an_ra(env: Env) -> None:
    env.as_user("engineer")
    run = start(env, RADIATION)
    assert run["stage"] == "WAITING_WORDING"
    assert count(env, m.PhraseDraft) == 1  # English first; the translations wait for it
    run = ok(env, run)  # continuing early: still waiting, and the same draft is not asked twice
    assert run["stage"] == "WAITING_WORDING" and count(env, m.PhraseDraft) == 1
    assert [s["agent"] for s in run["steps"]] == ["impact", "writer"]

    approve(env, "STERILE_R", "en")
    run = ok(env, run)
    assert run["stage"] == "WAITING_WORDING" and count(env, m.PhraseDraft) == 3
    approve(env, "STERILE_R", "de")
    with env.db() as s:
        (fr,) = s.scalars(select(m.PhraseDraft.id).where(m.PhraseDraft.language == "fr"))
    assert env.c.post(f"/api/v1/phrase-drafts/{fr}/adopt", json={}).status_code == 200
    run = ok(env, run)  # adopted by the engineer is not enough
    assert run["stage"] == "WAITING_WORDING"
    assert "an RA must approve it" in " ".join(run["steps"][1]["output"])
    env.as_user("ra")
    with env.db() as s:
        row = s.get(m.PhraseDraft, fr)
        assert row is not None and row.status == "ADOPTED"
    sha = next(
        d["adopted_text_sha256"]
        for d in env.c.get("/api/v1/phrase-drafts").json()["drafts"]
        if d["id"] == fr
    )
    body = {"reason": "checked", "text_sha256": sha}
    assert env.c.post(f"/api/v1/phrase-drafts/{fr}/approve", json=body).status_code == 200
    env.as_user("engineer")
    run = ok(env, run)
    assert run["stage"] == "WAITING_CONFIRM" and run["steps"][1]["result"] == "PASSED"


def test_an_interrupted_run_continues_without_drafting_or_committing_twice(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Interrupted(Exception):
        pass

    def broken(*_: Any, **__: Any) -> Any:
        raise Interrupted

    env.as_user("engineer")
    run = start(env, SHELF)
    with monkeypatch.context() as mp:
        mp.setattr(layout_suggestions, "suggest", broken)
        with pytest.raises(Interrupted):
            go(env, run)
    assert count(env, m.EcoRecord) == 1
    run = ok(env, run)  # still WAITING_CONFIRM: the commit is there and is not repeated
    assert run["stage"] == "WAITING_LAYOUT" and count(env, m.EcoRecord) == 1

    with monkeypatch.context() as mp:
        mp.setattr(lsvc, "verify_revision", broken)
        with pytest.raises(Interrupted):
            go(env, run, option=accepted(run))
    before = drafted(env, run["change_id"])
    run = ok(env, run, option=accepted(run))
    assert run["stage"] == "WAITING_SIGNATURES"
    assert drafted(env, run["change_id"]) == before == len(run["labels"])
