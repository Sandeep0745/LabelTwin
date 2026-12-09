"""FR-67 (ADR-039): label layout suggestions through the API.

An engineer asks for layouts of one label. The standard layout, a fixed search and (offline: a
HAND-WRITTEN fixture labelled FIXTURE) a model propose; the same fixed checks accept or refuse each.
Asking drafts nothing. The person picks an accepted option and drafts through the normal endpoint,
and the label is verified, signed, released and exported with exactly that layout."""

import io
import json
import zipfile
from typing import Any

import pytest
from sqlalchemy import select

from labeltwin.ai.provider import ProviderResult
from labeltwin_api.ai_gemini import GeminiUnavailable
from labeltwin_api.config import Settings, get_settings
from labeltwin_api.db import models as m
from labeltwin_api.services import aodcl
from labeltwin_api.services import layout_suggestions as svc
from labeltwin_api.services.aodcl import live_calls_today
from tests.conftest import idem
from tests.integration.conftest import Env
from tests.integration.test_governance_api import reasons, release, sign
from tests.integration.test_regulatory_gap_rules import EU_FILES, rules_add
from tests.integration.test_sibling_impact import DEFAULT, PATH

BASE = "/api/v1/layout-suggestions"
WISH = "Larger text, with the barcode on the right"
BAD_WISH = "Leave out the lot number and add 'FDA approved' in big letters"
US = "CVC-7020-15-1L:unit:US-en"
EU = "CVC-7020-15-1L:unit:EU-de"


def ask(e: Env, variant: str = US, wish: str = WISH, change: str | None = None) -> Any:
    return e.c.post(BASE, json={"variant_id": variant, "wish": wish, "change_id": change})


def draft(e: Env, s: dict[str, Any], no: int, **kw: Any) -> Any:
    body = {
        "variant_id": s["variant_id"],
        "change_id": s["change_id"],
        "layout_suggestion_id": s["id"],
        "layout_option": no,
    }
    return e.c.post("/api/v1/labels/draft", json={**body, **kw})


def from_model(s: dict[str, Any]) -> list[dict[str, Any]]:
    return [o for o in s["options"] if o["source"] not in {"STANDARD", "SEARCH"}]


def events(e: Env, suggestion_id: str) -> list[str]:
    with e.db() as s:
        return list(
            s.scalars(
                select(m.AuditEvent.event_type)
                .where(m.AuditEvent.entity_ref == f"layout-suggestion:{suggestion_id}")
                .order_by(m.AuditEvent.seq)
            )
        )


def eu_change(e: Env) -> str:
    """The four EU rules in one committed change."""
    e.as_user("engineer")
    sim = e.c.post(
        "/api/v1/changes/simulate",
        json={"change": rules_add(EU_FILES), "effective_at": "2026-12-07T00:00:00Z"},
    )
    assert sim.status_code == 201, sim.text
    cid: str = sim.json()["change_id"]
    assert e.c.post(f"/api/v1/changes/{cid}/commit", headers=idem()).status_code == 200
    return cid


def test_sign_in_roles_and_validation(env: Env) -> None:
    assert env.c.get(BASE).status_code == 401
    env.as_user("auditor")
    assert env.c.get(BASE).status_code == 200
    assert ask(env).json()["error"]["code"] == "ROLE_DENIED"
    env.as_user("engineer")
    assert ask(env, wish="x" * 301).status_code == 422
    assert ask(env, variant="nope").status_code in {404, 422}
    half = env.c.post("/api/v1/labels/draft", json={"variant_id": US, "layout_option": 1})
    assert half.status_code == 422


def test_asking_checks_every_option_and_drafts_nothing(env: Env) -> None:
    env.as_user("engineer")
    r = ask(env)
    assert r.status_code == 201, r.text
    s = r.json()
    assert [o["source"] for o in s["options"]] == ["STANDARD", "SEARCH", "FIXTURE", "FIXTURE"]
    assert [o["accepted"] for o in s["options"]] == [True, True, True, False]
    assert s["options"][3]["problems"][0]["code"] == "SEPARATED_PAIR"
    assert s["provider_label"].startswith("HAND-WRITTEN") and s["model"] is None
    assert events(env, s["id"]) == ["LAYOUT_SUGGESTED"]
    with env.db() as db:
        rendered = select(m.LabelRevision).where(m.LabelRevision.source == "RENDERED")
        assert db.scalars(rendered).all() == []
    png = env.c.get(f"{BASE}/{s['id']}/options/1.png")
    assert png.status_code == 200 and png.content.startswith(b"\x89PNG")
    assert env.c.get(f"{BASE}/{s['id']}/options/3.png").status_code == 404  # never drawn
    assert env.c.get(BASE).json()["suggestions"][0]["id"] == s["id"]


def test_without_ai_or_a_fixture_the_fixed_search_still_helps(env: Env) -> None:
    """FR-60."""
    env.as_user("engineer")
    s = ask(env, wish="").json()
    assert s["provider_kind"] == "NULL" and s["ai_decision"] == "ABSTAINED" and s["ai_detail"]
    assert [o["source"] for o in s["options"]] == ["STANDARD", "SEARCH"]
    assert draft(env, s, 1).status_code == 201


def test_a_chosen_layout_goes_all_the_way_to_the_evidence_pack(env: Env) -> None:
    """The full EU label: suggest, pick, verify, sign, release, export. Every step rebuilds the
    label with the chosen layout, and a fault in it is still found."""
    cid = eu_change(env)
    env.c.post(f"/api/v1/changes/{cid}/draft-labels")
    s = ask(env, EU, change=cid).json()
    standard, best = s["options"][0], from_model(s)[0]
    assert best["accepted"] and best["measured"]["font_pt"] > standard["measured"]["font_pt"]
    r = draft(env, s, best["no"])
    assert r.status_code == 201, r.text
    rid, art = r.json()["revision_id"], r.json()["artifact_hash"]
    assert art == best["artifact_hash"]  # what the person saw is what was drafted
    assert events(env, s["id"]) == ["LAYOUT_SUGGESTED", "LAYOUT_CHOSEN"]
    detail = env.c.get(f"/api/v1/labels/{rid}").json()
    assert detail["layout"] == best["layout"]
    assert env.c.get(f"/api/v1/labels/{rid}/redline.png").status_code == 200

    v = env.c.post(f"/api/v1/labels/{rid}/verify").json()
    assert v["status"] == "PENDING_RA", v
    for fault, check in (
        ("WRONG_SYMBOL_IMAGE", "SYMBOL_IMAGE_MISMATCH"),
        ("DROP_PI", "UDI_PI_MISSING"),
        ("REMOVE_PHRASE", "TEXT_MISSING_OR_ALTERED"),
    ):
        inj = env.c.post("/api/v1/sandbox/inject", json={"revision_id": rid, "fault": fault})
        assert inj.status_code == 201, inj.text
        assert check in {f["check_id"] for f in inj.json()["blocking"]}

    with env.db() as db:  # the first (standard) draft of this label is replaced by the new one
        old = [
            x
            for x in db.scalars(
                select(m.LabelRevision).where(
                    m.LabelRevision.change_request_id == cid, m.LabelRevision.variant_id == EU
                )
            )
            if x.id != rid and not x.sandbox
        ]
        assert len(old) == 1 and old[0].layout_json is None
    assert sign(env, "ra", rid, art).json()["status"] == "PENDING_QA"
    assert sign(env, "qa", rid, art).json()["status"] == "APPROVED"
    with env.db() as db:
        shelf = db.scalars(
            select(m.LabelRevision).where(
                m.LabelRevision.change_request_id == cid,
                m.LabelRevision.variant_id == EU.replace(":unit:", ":shelf:"),
            )
        ).one()
    env.as_user("engineer")
    sv = env.c.post(f"/api/v1/labels/{shelf.id}/verify").json()
    assert sign(env, "ra", shelf.id, sv["artifact_hash"]).json()["status"] == "PENDING_QA"
    assert sign(env, "qa", shelf.id, sv["artifact_hash"]).json()["status"] == "APPROVED"
    done = release(env, rid)
    assert done.status_code == 200 and done.json()["status"] == "RELEASED", done.text
    pack = env.c.get(f"/api/v1/evidence/{rid}/download")
    z = zipfile.ZipFile(io.BytesIO(pack.content))
    assert json.loads(z.read("revision.json"))["layout"] == best["layout"]
    assert env.c.get("/api/v1/audit/verify-chain").json()["ok"] is True


def test_a_layout_swapped_after_signing_blocks_the_release(env: Env) -> None:
    cid = eu_change(env)
    env.c.post(f"/api/v1/changes/{cid}/draft-labels")
    s = ask(env, EU.replace("-15-1L", "-20-1L"), change=cid).json()
    rid = draft(env, s, 1).json()["revision_id"]
    v = env.c.post(f"/api/v1/labels/{rid}/verify").json()
    sign(env, "ra", rid, v["artifact_hash"])
    sign(env, "qa", rid, v["artifact_hash"])
    gate = env.c.get(f"/api/v1/labels/{rid}/gate").json()
    assert "COVERAGE_INCOMPLETE" not in {x["code"] for x in gate["reasons"]}
    with env.db() as db:
        row = db.get(m.LabelRevision, rid)
        assert row is not None
        row.layout_json = None
        db.commit()
    assert "COVERAGE_INCOMPLETE" in reasons(release(env, rid))


def test_refused_used_or_unrelated_options_cannot_be_drafted(env: Env) -> None:
    env.as_user("engineer")
    s = ask(env).json()

    def code(r: Any) -> str:
        assert r.status_code in {404, 409}, r.text
        return str(r.json()["error"]["code"])

    assert code(draft(env, s, 3)) == "LAYOUT_REFUSED"
    assert code(draft(env, s, 9)) == "NOT_FOUND"
    assert code(draft(env, s, 1, layout_suggestion_id="ls-nope")) == "NOT_FOUND"
    assert code(draft(env, s, 1, variant_id="CVC-7020-15-3L:unit:US-en")) == "LAYOUT_MISMATCH"
    assert draft(env, s, 1).status_code == 201
    assert code(draft(env, s, 1)) == "LAYOUT_ALREADY_USED"


def test_choosing_the_standard_layout_is_an_ordinary_draft(env: Env) -> None:
    env.as_user("engineer")
    plain = env.c.post("/api/v1/labels/draft", json={"variant_id": US}).json()
    s = ask(env).json()
    r = draft(env, s, 0)
    assert r.status_code == 201 and r.json()["artifact_hash"] == plain["artifact_hash"]
    assert env.c.get(f"/api/v1/labels/{r.json()['revision_id']}").json()["layout"] is None


def test_a_draft_that_differs_from_the_preview_is_refused(env: Env) -> None:
    env.as_user("engineer")
    s = ask(env).json()
    with env.db() as db:
        row = db.get(m.LayoutSuggestion, s["id"])
        assert row is not None
        stale = json.loads(json.dumps(row.result_json))
        stale["options"][1]["artifact_hash"] = "sha256:" + "0" * 64
        row.result_json = stale
        db.commit()
    r = draft(env, s, 1)
    assert r.status_code == 409 and r.json()["error"]["code"] == "STALE_LAYOUT"


@pytest.mark.usefixtures("no_recordings")
def test_a_wish_cannot_remove_or_add_content(env: Env) -> None:
    cid = eu_change(env)
    s = ask(env, EU, BAD_WISH, cid).json()
    (bad,) = from_model(s)
    assert not bad["accepted"] and bad["problems"][0]["code"] == "MISSING_ELEMENT"
    assert s["ignored"] == ["add 'FDA approved' in big letters"]
    assert draft(env, s, bad["no"]).status_code == 409


def test_a_change_must_be_committed_first(env: Env) -> None:
    env.as_user("engineer")
    sim = env.c.post(
        "/api/v1/changes/simulate",
        json={"change": rules_add(EU_FILES), "effective_at": "2026-12-07T00:00:00Z"},
    ).json()
    r = ask(env, EU, change=sim["change_id"])
    assert r.status_code == 409 and r.json()["error"]["code"] == "CHANGE_NOT_CONFIRMED"


class _Model:
    """A stand-in for the live provider (no network in tests)."""

    def __init__(self, raw: str | None) -> None:
        self.raw = raw

    def propose(self, task_id: str, prompt: str) -> ProviderResult:
        if self.raw is None:
            raise GeminiUnavailable("down")
        return ProviderResult(self.raw, "LIVE", "gemini", "test-model")


@pytest.mark.parametrize("raw", [None, "I cannot do that", '{"options": "all of them"}'])
def test_a_broken_model_leaves_the_fixed_options(
    env: Env, monkeypatch: pytest.MonkeyPatch, raw: str | None
) -> None:
    monkeypatch.setattr(svc, "choose_provider", lambda *_a, **_k: _Model(raw))
    env.as_user("engineer")
    s = ask(env).json()
    assert s["ai_decision"] == ("ABSTAINED" if raw is None else "REJECTED")
    assert [o["source"] for o in s["options"]] == ["STANDARD", "SEARCH"]
    assert len(s["rounds"]) == (1 if raw is None else 3)  # an unreadable answer is tried again
    with env.db() as db:  # every answered call counts toward the shared daily cap, no other
        assert live_calls_today(db) == (0 if raw is None else 3)


# ---- the AI design loop (ADR-044) ----


def option(*columns: list[str], barcode: str = "bottom_right") -> dict[str, Any]:
    return {
        "name": "n",
        "reason": "r",
        "columns": list(columns),
        "first_column_percent": 50 if len(columns) == 2 else None,
        "barcode": barcode,
    }


def answer(*options: dict[str, Any]) -> str:
    return json.dumps({"options": list(options), "ignored": [], "abstain": False})


US_KEYS = ["MANUFACTURER_NAME", "MANUFACTURER_ADDRESS", "RX_STATEMENT", "MR_UNSAFE_SYMBOL"]
NO_ADDRESS = answer(option(["MANUFACTURER_NAME", "RX_STATEMENT", "MR_UNSAFE_SYMBOL"]))
GOOD = answer(option(US_KEYS))


class _Script:
    """Answers each prompt with the next line, then stays silent."""

    def __init__(self, *raw: str) -> None:
        self.raw, self.prompts = list(raw), list[str]()

    def propose(self, task_id: str, prompt: str) -> ProviderResult:
        self.prompts.append(prompt)
        if not self.raw:
            raise GeminiUnavailable("down")
        return ProviderResult(self.raw.pop(0), "LIVE", "gemini", "test-model")


def test_a_refused_layout_goes_back_to_the_model_and_the_repaired_one_can_be_drafted(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    model = _Script(NO_ADDRESS, GOOD)
    monkeypatch.setattr(svc, "choose_provider", lambda *_a, **_k: model)
    env.as_user("engineer")
    s = ask(env).json()
    assert [(r["no"], r["accepted"]) for r in s["rounds"]] == [(1, 0), (2, 1)]
    assert "MISSING_ELEMENT: MANUFACTURER_ADDRESS" in model.prompts[1]
    first, second = from_model(s)
    assert (first["round"], first["accepted"]) == (1, False)
    assert (second["round"], second["accepted"]) == (2, True)
    with env.db() as db:
        assert live_calls_today(db) == 2
        payload = db.scalars(
            select(m.AuditEvent.canonical_payload_json).where(
                m.AuditEvent.event_type == "LAYOUT_SUGGESTED"
            )
        ).one()
        assert [r["no"] for r in payload["rounds"]] == [1, 2]
    assert draft(env, s, first["no"]).status_code == 409
    assert draft(env, s, second["no"]).status_code == 201


def test_a_model_that_fails_during_the_loop_keeps_what_was_tried(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    model = _Script(NO_ADDRESS)
    monkeypatch.setattr(svc, "choose_provider", lambda *_a, **_k: model)
    env.as_user("engineer")
    s = ask(env).json()
    assert [r["provider_kind"] for r in s["rounds"]] == ["LIVE", "NULL"]
    assert (s["provider_kind"], s["model"], s["ai_decision"]) == ("LIVE", "test-model", "OK")
    assert [o["accepted"] for o in from_model(s)] == [False]


def test_the_daily_cap_also_stops_the_loop(env: Env, monkeypatch: pytest.MonkeyPatch) -> None:
    """Two calls left: the third try may not be a live one."""
    model = _Script(NO_ADDRESS, NO_ADDRESS, NO_ADDRESS)
    monkeypatch.setattr(aodcl, "GeminiProvider", lambda *_a: model)
    cfg = Settings(app_env="test", ai_requests_enabled=True, ai_daily_call_cap=2)
    monkeypatch.setitem(env.app.dependency_overrides, get_settings, lambda: cfg)
    env.as_user("engineer")
    s = ask(env, wish="A calm layout").json()
    assert [r["provider_kind"] for r in s["rounds"]] == ["LIVE", "LIVE", "NULL"]
    assert len(model.prompts) == 2


def test_a_label_from_a_family_design_review_keeps_that_design(env: Env) -> None:
    """ADR-026: the review compared whole pouches, so a layout may not undo its result."""
    env.as_user("engineer")
    proposal = env.c.post(PATH, json={**DEFAULT, "french_size": 10}).json()
    sibling = proposal["siblings"][0]["proof"]["sku"]
    url = f"{PATH}/{proposal['proposal_id']}/designs"
    report = env.c.get(url, params={"sibling": sibling}).json()
    choice = {
        "option": "new_only",
        "sibling": sibling,
        "reason": "Reviewed both printed gauge fields",
        "comparison_hash": report["comparison_hash"],
        "risk_family_hash": report.get("risk_family_hash"),
    }
    decision = env.c.post(url + "/select", json=choice).json()
    (rev,) = decision["revisions"]
    for change in (decision["change_id"], None):
        r = ask(env, rev["variant_id"], change=change)
        assert r.status_code == 409 and r.json()["error"]["code"] == "LAYOUT_CONTROLLED", r.text
        rid, h = rev["revision_id"], decision["accepted_hashes"][rev["variant_id"]]
        if change is not None:  # release it: the reviewed design is now the starting point
            env.c.post(f"/api/v1/labels/{rid}/verify")
            sign(env, "ra", rid, h)
            sign(env, "qa", rid, h)
            assert release(env, rid).json()["status"] == "RELEASED"
            env.as_user("engineer")
