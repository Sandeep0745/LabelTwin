"""Phase 4 exit tests: G1 end-to-end, T4 governance suite through the real API, I-6 rollback,
evidence pack + trace, judge sandbox, auth and operator reset (FR-50…FR-57, FR-72, FR-73)."""

import dataclasses
import io
import json
import socket
import zipfile
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.orm.exc import StaleDataError

from labeltwin.compiler.changes import apply_change, parse_change
from labeltwin.domain.catalog import PhraseLibrary
from labeltwin.evidence.pack import verify_pack
from labeltwin.rules.loader import Dataset
from labeltwin_api.config import Settings
from labeltwin_api.db import models as m
from labeltwin_api.services import governance as gov
from labeltwin_api.storage import LocalArtifactStore
from tests.conftest import CSRF, TEST_PASSWORD, idem, login
from tests.integration.conftest import Env

DEMO_A = {"type": "facts", "skus": "all", "set": {"mri_safety": "MR Conditional"}}
US_UNIT = ":unit:US-en"


# Env, env and base_ds live in tests/integration/conftest.py (shared with Phase 5/6 tests).


def to_pending_ra(e: Env) -> tuple[str, str, str]:
    """simulate -> commit -> draft -> verify, as the engineer. Returns (change, rev, hash)."""
    e.as_user("engineer")
    sim = e.c.post(
        "/api/v1/changes/simulate",
        json={"change": DEMO_A, "effective_at": "2026-11-25T00:00:00Z"},
    )
    assert sim.status_code == 201, sim.text
    cid = sim.json()["change_id"]
    committed = e.c.post(f"/api/v1/changes/{cid}/commit", headers=idem())
    assert committed.json()["status"] == "IMPACT_CONFIRMED"
    revs = e.c.post(f"/api/v1/changes/{cid}/draft-labels").json()["revisions"]
    rid = next(r["revision_id"] for r in revs if r["variant_id"].endswith(US_UNIT))
    v = e.c.post(f"/api/v1/labels/{rid}/verify").json()
    assert v["status"] == "PENDING_RA", v
    return cid, rid, v["artifact_hash"]


def sign(e: Env, uid: str, rid: str, artifact: str, decision: str = "APPROVE", **kw: Any) -> Any:
    e.as_user(uid)
    body = {
        "decision": decision,
        "reason": "checked for the demo",
        "password": TEST_PASSWORD,
        "artifact_hash": artifact,
    }
    body.update(kw)
    return e.c.post(f"/api/v1/approvals/{rid}/decision", json=body, headers=idem())


def to_approved(e: Env) -> tuple[str, str, str]:
    """As to_pending_ra, then RA and QA sign. The other pack level of the same SKU/market/language
    is verified and signed too, so the pair can be released together (ADR-037 release set)."""
    cid, rid, art = to_pending_ra(e)
    assert sign(e, "ra", rid, art).json()["status"] == "PENDING_QA"
    assert sign(e, "qa", rid, art).json()["status"] == "APPROVED"
    approve_siblings(e, cid, rid)
    return cid, rid, art


def approve_siblings(e: Env, cid: str, rid: str) -> None:
    """Verify and sign the other pack levels of rid's SKU/market/language in change cid."""
    for other in release_set_ids(e, cid, rid):
        e.as_user("engineer")
        v = e.c.post(f"/api/v1/labels/{other}/verify").json()
        assert sign(e, "ra", other, v["artifact_hash"]).json()["status"] == "PENDING_QA"
        assert sign(e, "qa", other, v["artifact_hash"]).json()["status"] == "APPROVED"


def release_set_ids(e: Env, cid: str, rid: str) -> list[str]:
    """Revisions of change cid for the other pack levels of rid's SKU, market and language."""
    with e.db() as s:
        sku, _, market = s.get(m.LabelRevision, rid).variant_id.split(":")
        return [
            r.id
            for r in s.scalars(
                select(m.LabelRevision).where(m.LabelRevision.change_request_id == cid)
            )
            if r.id != rid
            and r.variant_id.split(":")[0] == sku
            and r.variant_id.split(":")[2] == market
        ]


def release(e: Env, rid: str, uid: str = "qa") -> Any:
    e.as_user(uid)
    return e.c.post(f"/api/v1/labels/{rid}/release", headers=idem())


def reasons(r: Any) -> set[str]:
    assert r.status_code == 409 and r.json()["error"]["code"] == "GATE_BLOCKED", r.text
    return {x["code"] for x in r.json()["error"]["details"]["reasons"]}


@pytest.fixture
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_a: Any, **_k: Any) -> None:
        raise AssertionError("network access attempted")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


# ---------------------------------------------------------------- G1


def test_g1_end_to_end_offline_without_ai(env: Env, no_network: None) -> None:
    """G1: simulate -> commit -> draft -> render -> verify -> RA -> QA -> release -> evidence
    pack, with no network and no AI key; plus a fault-injected revision that is blocked."""
    assert Settings(app_env="test").ai_requests_enabled is False
    cid, rid, art = to_approved(env)
    env.as_user("engineer")
    assert env.c.get(f"/api/v1/labels/{rid}/gate").json()["allowed"] is True
    r = release(env, rid)
    assert r.status_code == 200 and r.json()["status"] == "RELEASED", r.text

    pack = env.c.get(f"/api/v1/evidence/{rid}/download")
    assert pack.headers["content-type"] == "application/zip"
    assert verify_pack(pack.content) == []
    z = zipfile.ZipFile(io.BytesIO(pack.content))
    names = set(z.namelist())
    assert {
        "manifest.json",
        "artwork/label.pdf",
        "governance/approvals.json",
        "change/eco.json",
        "audit/ledger_excerpt.json",
        "trace/trace.json",
        "legend.json",
    } <= names
    assert any(n.startswith("sources/") for n in names)
    completeness = json.loads(z.read("trace/completeness.json"))
    assert completeness and all(v == [] for v in completeness.values()), completeness
    approvals = json.loads(z.read("governance/approvals.json"))
    assert {a["role"] for a in approvals} == {"RA", "QA"}
    assert all("not a validated e-signature" in a["control"] for a in approvals)
    assert json.loads(z.read("audit/chain_check.json"))["ok"] is True

    # fault-injected copy of the same artifact: blocked, never releasable
    inj = env.c.post("/api/v1/sandbox/inject", json={"revision_id": rid, "fault": "DROP_PI"})
    assert inj.status_code == 201, inj.text
    body = inj.json()
    assert body["gate"]["allowed"] is False
    assert "UDI_PI_MISSING" in {f["check_id"] for f in body["blocking"]}
    assert "SANDBOX_REVISION" in reasons(release(env, body["sandbox_revision_id"]))
    assert env.c.get("/api/v1/audit/verify-chain").json()["ok"] is True


def test_trace_complete_for_released_element(env: Env) -> None:
    """FR-56: element -> obligation -> rule -> source -> fact -> approval -> ECO."""
    _, rid, _ = to_approved(env)
    release(env, rid)
    t = env.c.get(f"/api/v1/labels/{rid}/trace/MR_CONDITIONS_STATEMENT").json()
    assert t["missing_links"] == []
    assert t["obligation"]["element_key"] == "MR_CONDITIONS_STATEMENT"
    assert t["rules"][0]["rule"].startswith("US-MR-CONDITIONAL")
    assert t["rules"][0]["source"]["verified"] is True
    assert {"key": "mri_safety", "value": "MR Conditional"} in t["facts"]
    assert {a["role"] for a in t["approvals"]} == {"RA", "QA"}
    assert t["eco"]["status"] == "CLOSED" or t["eco"]["status"] == "OPEN"
    header = env.c.get(f"/api/v1/labels/{rid}/trace/DEVICE_IDENTIFICATION").json()
    assert header["obligation"] is None and header["non_obligation_exception"]


def test_change_closes_when_every_affected_variant_is_released(env: Env) -> None:
    cid, rid, art = to_approved(env)
    assert release(env, rid).json()["released_with"] == release_set_ids(env, cid, rid)
    with env.db() as s:
        assert s.get(m.ChangeRequest, cid).status == "AUTHORING"  # 6 variants still pending
        others = [
            r.id
            for r in s.scalars(
                select(m.LabelRevision).where(m.LabelRevision.change_request_id == cid)
            )
            if r.status != "RELEASED"
        ]
    for other in others:
        env.as_user("engineer")
        v = env.c.post(f"/api/v1/labels/{other}/verify").json()
        sign(env, "ra", other, v["artifact_hash"])
        sign(env, "qa", other, v["artifact_hash"])
    released: set[str] = set()
    for other in others:
        if other not in released:
            r = release(env, other)
            assert r.status_code == 200, r.text
            released |= {other, *r.json()["released_with"]}
    with env.db() as s:
        assert s.get(m.ChangeRequest, cid).status == "RELEASED"
        eco = s.scalars(select(m.EcoRecord).where(m.EcoRecord.change_request_id == cid)).one()
        assert eco.status == "CLOSED" and eco.actual_impact_hash == eco.expected_impact_hash


# ---------------------------------------------------------------- T4 through the API


def test_t4_unauthorized_roles_and_anonymous(env: Env) -> None:
    anon = TestClient(env.app, headers=CSRF)
    assert anon.post("/api/v1/changes/simulate", json={"change": DEMO_A}).status_code == 401
    cid, rid, art = to_pending_ra(env)
    r = sign(env, "engineer", rid, art)
    assert r.status_code == 403 and r.json()["error"]["code"] == "ROLE_DENIED"
    env.as_user("auditor")
    assert env.c.post(f"/api/v1/labels/{rid}/verify").status_code == 403
    env.as_user("ra")
    assert env.c.post(f"/api/v1/labels/{rid}/release", headers=idem()).status_code == 403
    env.as_user("engineer")
    r = env.c.post("/api/v1/demo/seed")
    assert r.status_code == 403 and r.json()["error"]["code"] == "ROLE_DENIED"


def test_t4_missing_signature_and_failed_reauthentication(env: Env) -> None:
    _, rid, art = to_pending_ra(env)
    assert {"STATE_NOT_APPROVED", "MISSING_RA_APPROVAL", "MISSING_QA_APPROVAL"} <= reasons(
        release(env, rid)
    )
    r = sign(env, "ra", rid, art, password="wrong")  # noqa: S106  (deliberately wrong)
    assert r.status_code == 401 and r.json()["error"]["code"] == "SIGNATURE_FAILED"
    with env.db() as s:
        assert s.scalar(select(func.count()).select_from(m.Approval)) == 0
    sign(env, "ra", rid, art)
    assert "MISSING_QA_APPROVAL" in reasons(release(env, rid))


def test_t4_stale_artifact(env: Env) -> None:
    _, rid, art = to_pending_ra(env)
    r = sign(env, "ra", rid, art, artifact_hash="sha256:" + "0" * 64)
    assert r.status_code == 409 and r.json()["error"]["code"] == "STALE_ARTIFACT"
    sign(env, "ra", rid, art)
    sign(env, "qa", rid, art)
    path = env.store_root / art[7:9] / f"{art[7:]}.pdf"
    path.write_bytes(path.read_bytes() + b"%swapped")  # file replaced after both signatures
    assert {"STALE_ARTIFACT", "STALE_RA_APPROVAL", "STALE_QA_APPROVAL"} <= reasons(
        release(env, rid)
    )


def _with_rule_title(ds: Dataset, title: str) -> Dataset:
    rules = [r.model_copy(update={"title": title}) if r.id == "US-RX-ONLY" else r for r in ds.rules]
    return dataclasses.replace(ds, rules=rules)


def _with_library(ds: Dataset, edit: Any) -> Dataset:
    raw = ds.library.model_dump(mode="json")
    edit(raw)
    return dataclasses.replace(ds, library=PhraseLibrary.model_validate(raw))


def _drafts(raw: dict[str, Any]) -> None:
    for p in raw["phrases"]:
        for t in p["translations"].values():
            t.update(status="DRAFT_PENDING_REVIEW", reviewed_by=None, reviewer_kind="human")


@pytest.mark.parametrize("what", ["rules", "facts", "phrases"])
def test_t4_stale_inputs_after_signing(env: Env, base_ds: Dataset, what: str) -> None:
    """I-5: any change to rules, facts or phrases after signing voids the approvals."""
    _, rid, _ = to_approved(env)
    if what == "rules":
        env.use(_with_rule_title(base_ds, "Prescription device statement (edited)"))
        expected = {"STALE_RULESET", "STALE_RA_APPROVAL", "STALE_QA_APPROVAL"}
    elif what == "facts":
        fam, _ = apply_change(
            base_ds.family,
            list(base_ds.rules),
            "C",
            parse_change({"type": "facts", "skus": "all", "set": {"rx_device": True}}),
        )
        env.use(dataclasses.replace(base_ds, family=fam))
        # rx_device was already true: re-applying the same value must NOT be called stale
        assert release(env, rid).status_code == 200
        return
    else:

        def reword(raw: dict[str, Any]) -> None:
            raw["phrases"][0]["translations"]["en"]["text"] = "Rx only."

        env.use(_with_library(base_ds, reword))
        expected = {"STALE_PHRASES", "STALE_RA_APPROVAL", "STALE_QA_APPROVAL"}
    assert expected <= reasons(release(env, rid))


def test_t4_stale_facts_and_unknown_after_signing(env: Env, base_ds: Dataset) -> None:
    _, rid, _ = to_approved(env)
    fam, _ = apply_change(
        base_ds.family,
        list(base_ds.rules),
        "C",
        parse_change({"type": "facts", "skus": "all", "set": {"rx_device": None}}),
    )
    env.use(dataclasses.replace(base_ds, family=fam))
    got = reasons(release(env, rid))
    assert {"STALE_FACTS", "UNRESOLVED_UNKNOWN_OR_CONFLICT", "STALE_RA_APPROVAL"} <= got


def test_t4_unapproved_phrase_blocks_and_cannot_be_signed(env: Env, base_ds: Dataset) -> None:
    _, rid, _ = to_approved(env)
    env.use(_with_library(base_ds, _drafts))
    assert {"UNAPPROVED_PHRASE", "STALE_PHRASES"} <= reasons(release(env, rid))
    # a label drafted while phrases are drafts fails verification and never reaches RA
    env.as_user("engineer")
    rev = env.c.post("/api/v1/labels/draft", json={"variant_id": "CVC-7020-15-1L:unit:US-en"})
    rid2 = rev.json()["revision_id"]
    v = env.c.post(f"/api/v1/labels/{rid2}/verify").json()
    assert v["status"] == "NEEDS_CORRECTION"
    assert "UNAPPROVED_PHRASE" in {
        f["check_id"] for f in v["findings"] if f["severity"] == "blocking"
    }
    r = sign(env, "ra", rid2, v["artifact_hash"])
    assert r.status_code == 409 and r.json()["error"]["code"] == "WRONG_STAGE"


def test_t4_illegal_transitions(env: Env) -> None:
    env.as_user("engineer")
    sim = env.c.post("/api/v1/changes/simulate", json={"change": DEMO_A}).json()
    r = env.c.post(f"/api/v1/changes/{sim['change_id']}/draft-labels")
    assert r.status_code == 409 and r.json()["error"]["code"] == "CHANGE_NOT_CONFIRMED"
    env.c.post(f"/api/v1/changes/{sim['change_id']}/commit", headers=idem())
    r = env.c.post(f"/api/v1/changes/{sim['change_id']}/commit", headers=idem())
    assert r.status_code == 409 and r.json()["error"]["code"] == "ILLEGAL_TRANSITION"

    # Same (committed) change: a second commit would be CHANGE_IN_FLIGHT (ADR-021 d).
    revs = env.c.post(f"/api/v1/changes/{sim['change_id']}/draft-labels").json()["revisions"]
    rid = next(r["revision_id"] for r in revs if r["variant_id"].endswith(US_UNIT))
    v = env.c.post(f"/api/v1/labels/{rid}/verify").json()
    assert v["status"] == "PENDING_RA", v
    art = v["artifact_hash"]
    r = sign(env, "qa", rid, art)  # QA before RA
    assert r.status_code == 409 and r.json()["error"]["code"] == "WRONG_STAGE"
    sign(env, "ra", rid, art)
    env.as_user("engineer")
    r = env.c.post(f"/api/v1/labels/{rid}/verify")  # re-verify after RA signed
    assert r.status_code == 409 and r.json()["error"]["code"] == "ILLEGAL_TRANSITION"
    sign(env, "qa", rid, art, decision="REJECT")
    assert release(env, rid).status_code == 409
    r = sign(env, "ra", rid, art)
    assert r.status_code == 409  # rejected is final for this revision


def test_t4_signer_disabled_after_signing(env: Env) -> None:
    _, rid, _ = to_approved(env)
    with env.db() as s:
        s.get(m.User, "ra").disabled_at = datetime.now(UTC)
        s.commit()
    assert "RA_NOT_AUTHORIZED" in reasons(release(env, rid))


def test_t4_ledger_tamper_is_detected(env: Env) -> None:
    to_approved(env)
    env.as_user("auditor")
    assert env.c.get("/api/v1/audit/verify-chain").json()["ok"] is True
    with env.db() as s:
        row = s.scalars(select(m.AuditEvent).where(m.AuditEvent.event_type == "SIGNATURE")).first()
        assert row is not None
        bad_seq = row.seq
        s.execute(
            update(m.AuditEvent)
            .where(m.AuditEvent.seq == bad_seq)
            .values(canonical_payload_json={**row.canonical_payload_json, "decision": "REJECT"})
        )
        s.commit()
    report = env.c.get("/api/v1/audit/verify-chain").json()
    assert report["ok"] is False and report["first_bad_seq"] == bad_seq
    assert "tamper-evident only" in report["limitation"]


def test_t4_csrf_header_required(env: Env) -> None:
    bare = TestClient(env.app)
    r = bare.post("/api/v1/auth/login", json={"user_id": "ra", "password": TEST_PASSWORD})
    assert r.status_code == 403 and r.json()["error"]["code"] == "CSRF_REQUIRED"


# ---------------------------------------------------------------- I-6 and concurrency


def test_i6_ledger_and_state_change_roll_back_together(
    env: Env, base_ds: Dataset, monkeypatch: pytest.MonkeyPatch
) -> None:
    """I-6: if the transaction fails after the ledger write, neither persists (and vice versa)."""
    _, rid, art = to_pending_ra(env)
    store = LocalArtifactStore(env.store_root)
    with env.db() as s:
        before = s.scalar(select(func.count()).select_from(m.AuditEvent))
        ra = s.get(m.User, "ra")

        def boom() -> None:
            raise RuntimeError("disk full")

        monkeypatch.setattr(s, "commit", boom)
        with pytest.raises(RuntimeError):
            gov.decide(s, base_ds, store, ra, rid, "APPROVE", "ok", TEST_PASSWORD, art)
        s.rollback()
    with env.db() as s:
        assert s.get(m.LabelRevision, rid).status == "PENDING_RA"
        assert s.scalar(select(func.count()).select_from(m.Approval)) == 0
        assert s.scalar(select(func.count()).select_from(m.AuditEvent)) == before

    # ledger write fails -> the state change is not committed either
    from labeltwin_api.services import workflow

    def ledger_down(*_a: Any, **_k: Any) -> None:
        raise RuntimeError("ledger unavailable")

    monkeypatch.setattr(workflow.ledger, "append", ledger_down)
    with env.db() as s:
        with pytest.raises(RuntimeError):
            gov.decide(
                s, base_ds, store, s.get(m.User, "ra"), rid, "APPROVE", "ok", TEST_PASSWORD, art
            )
        s.rollback()
    with env.db() as s:
        assert s.get(m.LabelRevision, rid).status == "PENDING_RA"
        assert s.scalar(select(func.count()).select_from(m.Approval)) == 0


def test_concurrent_update_is_rejected(env: Env) -> None:
    """PROJECT.md §5.3: optimistic locking, never last-write-wins."""
    _, rid, _ = to_pending_ra(env)
    a, b = env.db(), env.db()
    ra, rb = a.get(m.LabelRevision, rid), b.get(m.LabelRevision, rid)
    ra.status = "PENDING_QA"
    a.commit()
    rb.status = "NEEDS_CORRECTION"
    with pytest.raises(StaleDataError):
        b.commit()
    a.close()
    b.close()


# ---------------------------------------------------------------- sandbox, auth, reset


@pytest.mark.parametrize(
    "fault,value,check",
    [
        ("CORRUPT_GTIN", None, "UDI_INVALID"),
        ("WRONG_DI", "00614141702039", "UDI_DI_MISMATCH"),
        ("PLAIN_DATAMATRIX", None, "UDI_NOT_GS1"),
        ("REMOVE_PHRASE", "RX_STATEMENT", "TEXT_MISSING_OR_ALTERED"),
        ("SWAP_FILE", None, "ARTIFACT_HASH_MISMATCH"),
        ("UNKNOWN_FACT", "rx_device", "UNRESOLVED_UNKNOWN"),
        ("CONFLICT_FACT", None, "UNRESOLVED_CONFLICT"),
        ("WRONG_SYMBOL_IMAGE", "MR_UNSAFE", "SYMBOL_IMAGE_MISMATCH"),
    ],
)
def test_sandbox_faults_are_blocked(env: Env, fault: str, value: str | None, check: str) -> None:
    """FR-72 / M-8: every judge-injected fault is caught and the gate refuses release."""
    _, rid, _ = to_pending_ra(env)
    r = env.c.post(
        "/api/v1/sandbox/inject", json={"revision_id": rid, "fault": fault, "value": value}
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert check in {f["check_id"] for f in body["blocking"]}, body["blocking"]
    assert body["gate"]["allowed"] is False
    assert {"SANDBOX_REVISION", "BLOCKING_FINDINGS"} <= {x["code"] for x in body["gate"]["reasons"]}
    sid = body["sandbox_revision_id"]
    r = sign(env, "ra", sid, "sha256:" + "0" * 64)
    assert r.status_code == 409 and r.json()["error"]["code"] in {"SANDBOX_REVISION", "WRONG_STAGE"}
    with env.db() as s:
        assert s.get(m.LabelRevision, rid).status == "PENDING_RA"  # the source is untouched


def test_sandbox_input_is_bounded(env: Env) -> None:
    _, rid, _ = to_pending_ra(env)
    bad = [
        {"revision_id": rid, "fault": "WRONG_DI", "value": "12345"},
        {"revision_id": rid, "fault": "REMOVE_PHRASE", "value": "../../etc"},
        {"revision_id": rid, "fault": "DELETE_DB"},
    ]
    for body in bad:
        assert env.c.post("/api/v1/sandbox/inject", json=body).status_code == 422


def test_login_logout_and_tampered_cookie(env: Env) -> None:
    c = env.c
    r = c.post("/api/v1/auth/login", json={"user_id": "ra", "password": "nope"})
    assert r.status_code == 401
    r = c.post("/api/v1/auth/login", json={"user_id": "ghost", "password": "nope"})
    assert r.status_code == 401
    login(c, "ra")
    assert c.get("/api/v1/auth/me").json()["role"] == "RA"
    cookie = c.cookies.get("lt_session")
    assert cookie and "." in cookie
    c.post("/api/v1/auth/logout")
    assert c.get("/api/v1/auth/me").json() is None
    c.cookies.clear()
    c.cookies.set("lt_session", cookie)  # replay after logout: revoked server-side
    assert c.get("/api/v1/auth/me").json() is None
    c.cookies.clear()
    login(c, "ra")
    good = c.cookies.get("lt_session")
    assert good is not None and c.get("/api/v1/auth/me").json()["role"] == "RA"
    c.cookies.clear()
    c.cookies.set("lt_session", good[:-1] + ("0" if good[-1] != "0" else "1"))
    assert c.get("/api/v1/auth/me").json() is None
    with env.db() as s:
        assert all(u.password_hash.startswith("$argon2") for u in s.scalars(select(m.User)))


def test_operator_reset_keeps_ledger_and_removes_sandbox(env: Env) -> None:
    _, rid, _ = to_pending_ra(env)
    env.c.post("/api/v1/sandbox/inject", json={"revision_id": rid, "fault": "DROP_PI"})
    env.as_user("operator")
    r = env.c.post("/api/v1/demo/seed")
    assert r.status_code == 200, r.text
    with env.db() as s:
        assert (
            s.scalar(
                select(func.count()).select_from(m.LabelRevision).where(m.LabelRevision.sandbox)
            )
            == 0
        )
        assert s.scalar(select(func.count()).select_from(m.ChangeRequest)) == 0
        last = s.scalars(select(m.AuditEvent).order_by(m.AuditEvent.seq.desc())).first()
        assert last is not None and last.event_type == "DEMO_RESET" and last.actor_id == "operator"
    assert env.c.get("/api/v1/audit/verify-chain").json()["ok"] is True


def test_t4_deleting_the_latest_events_is_detected_by_the_release_anchor(env: Env) -> None:
    """FR-54 (fix 9): a release anchors the ledger head outside the database; deleting the
    newest events afterwards (which keeps the chain self-consistent) is reported, and a head
    taken from an exported evidence pack can be checked the same way."""
    _, rid, _ = to_approved(env)
    assert release(env, rid).status_code == 200
    anchors = env.store_root.parent / "ledger" / "anchors.jsonl"
    assert anchors.is_file() and f"release:{rid}" in anchors.read_text(encoding="utf-8")
    env.as_user("auditor")
    ok = env.c.get("/api/v1/audit/verify-chain").json()
    assert ok["ok"] is True and ok["anchors_checked"] >= 1
    pack = zipfile.ZipFile(io.BytesIO(env.c.get(f"/api/v1/evidence/{rid}/download").content))
    exported = json.loads(pack.read("audit/ledger_head.json"))
    with env.db() as s:
        last = s.scalar(select(func.max(m.AuditEvent.seq)))
        s.execute(m.AuditEvent.__table__.delete().where(m.AuditEvent.seq >= last - 1))
        s.commit()
    report = env.c.get("/api/v1/audit/verify-chain").json()
    assert report["ok"] is False and "truncated" in report["problem"], report
    anchors.unlink()  # even with the server-side anchors gone, the exported head still tells
    r = env.c.get("/api/v1/audit/verify-chain", params=exported).json()
    assert r["ok"] is False and "exported evidence pack" in r["problem"], r
