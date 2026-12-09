"""Scorecard phase 8 (ADR-052): approvals carry an Ed25519 signature that anyone can check with the
signer's public key, and that breaks when anything signed is changed."""

import base64
from typing import Any

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from sqlalchemy import func, select, update

from labeltwin.domain.hashing import content_hash
from labeltwin_api import signing
from labeltwin_api.db import models as m
from tests.conftest import TEST_PASSWORD
from tests.integration.conftest import Env
from tests.integration.test_governance_api import release, sign, to_approved, to_pending_ra


def approvals(e: Env, rid: str) -> list[dict[str, Any]]:
    e.as_user("qa")
    shown: list[dict[str, Any]] = e.c.get(f"/api/v1/approvals/{rid}").json()
    return shown


def test_each_signature_checks_out_with_the_public_key_alone(env: Env) -> None:
    _, rid, art = to_approved(env)
    shown = approvals(env, rid)
    assert [a["role"] for a in shown] == ["RA", "QA"]
    assert {a["signature_check"] for a in shown} == {"VALID"}
    assert shown[0]["public_key"] != shown[1]["public_key"]  # one key per signer
    with env.db() as s:
        for a in s.scalars(select(m.Approval).where(m.Approval.revision_id == rid)):
            # What a person outside the app does: rebuild the manifest, hash it, check it.
            digest = content_hash(signing.manifest(a))
            assert digest == a.manifest_hash and a.signed_artifact_hash == art
            key = next(x for x in shown if x["approval_id"] == a.id)["public_key"]
            Ed25519PublicKey.from_public_bytes(base64.b64decode(key)).verify(
                base64.b64decode(a.signature or ""), digest.encode("ascii")
            )


def test_the_signature_is_in_the_hash_chained_ledger(env: Env) -> None:
    _, rid, _ = to_approved(env)
    with env.db() as s:
        stored = {a.id: a.signature for a in s.scalars(select(m.Approval))}
        events = s.scalars(
            select(m.AuditEvent).where(
                m.AuditEvent.entity_ref == f"revision:{rid}", m.AuditEvent.event_type == "SIGNATURE"
            )
        )
        logged = [e.canonical_payload_json for e in events]
    assert logged and all(p["signature"] == stored[p["approval_id"]] for p in logged)


def test_a_wrong_password_signs_nothing_and_makes_no_key(env: Env) -> None:
    _, rid, art = to_pending_ra(env)
    r = sign(env, "ra", rid, art, password="wrong")  # noqa: S106 (a deliberately wrong one)
    assert r.status_code == 401 and r.json()["error"]["code"] == "SIGNATURE_FAILED"
    with env.db() as s:
        assert s.scalar(select(func.count()).select_from(m.SigningKey)) == 0


def test_a_changed_approval_breaks_its_signature_and_blocks_release(env: Env) -> None:
    _, rid, _ = to_approved(env)
    with env.db() as s:
        s.execute(
            update(m.Approval)
            .where(m.Approval.revision_id == rid, m.Approval.role == "QA")
            .values(reason="edited later in the database")
        )
        s.commit()
    assert [a["signature_check"] for a in approvals(env, rid)] == ["VALID", "INVALID"]
    r = release(env, rid)
    assert r.status_code == 409 and r.json()["error"]["code"] == "SIGNATURE_INVALID", r.text


def test_a_swapped_public_key_is_caught(env: Env) -> None:
    _, rid, _ = to_approved(env)
    with env.db() as s:
        ra, qa = (
            s.scalars(select(m.SigningKey).where(m.SigningKey.user_id == u)).one()
            for u in ("ra", "qa")
        )
        s.execute(
            update(m.SigningKey).where(m.SigningKey.id == ra.id).values(public_key=qa.public_key)
        )
        s.commit()
    assert [a["signature_check"] for a in approvals(env, rid)] == ["INVALID", "VALID"]


def test_a_new_password_gets_a_new_key_and_old_signatures_still_check(env: Env) -> None:
    _, rid, _ = to_approved(env)
    with env.db() as s:
        ra = s.get(m.User, "ra")
        assert ra is not None
        old = s.scalars(select(m.SigningKey).where(m.SigningKey.user_id == "ra")).one()
        same, _ = signing.signing_key(s, ra, TEST_PASSWORD)
        assert same.id == old.id
        new, _ = signing.signing_key(s, ra, "a new password")  # noqa: S106 (test value)
        s.commit()
        assert new.id != old.id and old.retired_at is not None and new.retired_at is None
        a = s.scalars(select(m.Approval).where(m.Approval.actor_id == "ra")).first()
        assert a is not None and signing.check(s, a) == "VALID"


def test_an_approval_from_before_signatures_is_shown_unsigned(env: Env) -> None:
    _, rid, _ = to_approved(env)
    with env.db() as s:
        s.execute(
            update(m.Approval)
            .where(m.Approval.revision_id == rid)
            .values(signature=None, signing_key_id=None, manifest_hash=None)
        )
        s.commit()
    assert {a["signature_check"] for a in approvals(env, rid)} == {"UNSIGNED"}
