"""Cryptographic signatures on approvals (ADR-052; FR-52, FR-57).

Every signer has an Ed25519 key. Its private half is stored only encrypted with a key derived from
the signer's password (scrypt, then AES-GCM), so the server can sign for them only in the request
where they re-enter that password. The signature covers the manifest: who signed, in which role,
what the signature means, when, and every hash they reviewed. Anyone holding the public key can
check it without the app; changing a single field of a stored approval breaks it.

Still a "Part 11-style demonstration control", never "Part 11 compliant": keys live in the same
database as the approvals, and no certificate authority or hardware key is involved.
"""

import base64
import hashlib
import secrets
from datetime import UTC, datetime
from typing import Any, Literal

from cryptography.exceptions import InvalidSignature, InvalidTag
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from sqlalchemy import select
from sqlalchemy.orm import Session

from labeltwin.domain.hashing import content_hash
from labeltwin_api.db import models as m

ALGORITHM = "Ed25519"
SCRYPT = {"n": 2**14, "r": 8, "p": 1, "dklen": 32}
Check = Literal["VALID", "INVALID", "UNSIGNED"]


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def _unb64(text: str) -> bytes:
    return base64.b64decode(text.encode("ascii"), validate=True)


def _utc(dt: datetime) -> str:
    """The same text before and after a database round trip (SQLite drops the time zone)."""
    if dt.tzinfo is not None:
        dt = dt.astimezone(UTC).replace(tzinfo=None)
    return dt.isoformat(timespec="microseconds")


def manifest(a: m.Approval) -> dict[str, Any]:
    """Exactly what is signed. Only fields stored on the approval row, so it can be rebuilt."""
    return {
        "algorithm": ALGORITHM,
        "approval_id": a.id,
        "revision_id": a.revision_id,
        "actor_id": a.actor_id,
        "role": a.role,
        "decision": a.decision,
        "meaning": a.meaning,
        "reason": a.reason,
        "signed_at_utc": _utc(a.signed_at),
        "artifact_hash": a.signed_artifact_hash,
        "ruleset_hash": a.signed_ruleset_hash,
        "facts_hash": a.signed_facts_hash,
        "phrase_hash": a.signed_phrase_hash,
        "verifier_version": a.verifier_version,
        "validation_run_id": a.validation_run_id,
        "signing_key_id": a.signing_key_id,
    }


def _wrapping_key(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, **SCRYPT)


def _aad(user_id: str, key_id: str) -> bytes:
    return f"labeltwin-signing-key|{user_id}|{key_id}".encode()


def _unwrap(row: m.SigningKey, password: str) -> Ed25519PrivateKey | None:
    blob = _unb64(row.wrapped_key)
    try:
        raw = AESGCM(_wrapping_key(password, _unb64(row.salt))).decrypt(
            blob[:12], blob[12:], _aad(row.user_id, row.id)
        )
    except InvalidTag:
        return None
    return Ed25519PrivateKey.from_private_bytes(raw)


def _new_key(session: Session, user: m.User, password: str) -> tuple[m.SigningKey, Any]:
    private = Ed25519PrivateKey.generate()
    key_id, salt, nonce = f"key-{secrets.token_hex(6)}", secrets.token_bytes(16), os_nonce()
    raw = private.private_bytes_raw()
    sealed = AESGCM(_wrapping_key(password, salt)).encrypt(nonce, raw, _aad(user.id, key_id))
    row = m.SigningKey(
        id=key_id,
        user_id=user.id,
        public_key=_b64(private.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)),
        wrapped_key=_b64(nonce + sealed),
        salt=_b64(salt),
        created_at=datetime.now(UTC),
    )
    session.add(row)
    session.flush()
    return row, private


def os_nonce() -> bytes:
    return secrets.token_bytes(12)


def signing_key(session: Session, user: m.User, password: str) -> tuple[m.SigningKey, Any]:
    """The signer's active key, opened with the password they just re-entered. Call only after
    that password was checked. If it no longer opens the key (the password was changed), the old
    key is retired, kept for checking old signatures, and a new one is made."""
    active = session.scalars(
        select(m.SigningKey).where(
            m.SigningKey.user_id == user.id, m.SigningKey.retired_at.is_(None)
        )
    ).first()
    if active is not None:
        private = _unwrap(active, password)
        if private is not None:
            return active, private
        active.retired_at = datetime.now(UTC)
    return _new_key(session, user, password)


def sign(session: Session, user: m.User, password: str, a: m.Approval) -> None:
    """Fill the approval's key id, manifest hash and signature."""
    key, private = signing_key(session, user, password)
    a.signing_key_id = key.id
    a.manifest_hash = content_hash(manifest(a))
    a.signature = _b64(private.sign(a.manifest_hash.encode("ascii")))


def check(session: Session, a: m.Approval) -> Check:
    """Rebuilt from the stored row: any changed field, hash, key or signature gives INVALID."""
    if a.signature is None or a.signing_key_id is None:
        return "UNSIGNED"
    key = session.get(m.SigningKey, a.signing_key_id)
    if key is None or key.user_id != a.actor_id:
        return "INVALID"
    digest = content_hash(manifest(a))
    if digest != a.manifest_hash:
        return "INVALID"
    try:
        Ed25519PublicKey.from_public_bytes(_unb64(key.public_key)).verify(
            _unb64(a.signature), digest.encode("ascii")
        )
    except (InvalidSignature, ValueError):
        return "INVALID"
    return "VALID"


def public_record(session: Session, a: m.Approval) -> dict[str, Any]:
    """What a person outside the app needs to check the signature themselves."""
    key = session.get(m.SigningKey, a.signing_key_id) if a.signing_key_id else None
    return {
        "algorithm": ALGORITHM,
        "signing_key_id": a.signing_key_id,
        "public_key": key.public_key if key else None,
        "manifest_hash": a.manifest_hash,
        "signature": a.signature,
        "check": check(session, a),
    }
