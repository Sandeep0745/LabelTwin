"""Artwork comparison: approved vs revised label PDF (FR-46, ADR-030). Advisory only.

The approved side is an upload or a released (or superseded) LabelTwin revision from the artifact
store. Uploads are never stored. The result says what differs, never whether a difference is
acceptable, and cannot sign, approve or release anything; one ledger event records both file
hashes, the revision used and the change codes.
"""

import base64
from typing import Any

from sqlalchemy.orm import Session

from labeltwin.verification.artwork_compare import compare_artwork
from labeltwin.verification.upload_check import UploadError
from labeltwin_api.db import models as m
from labeltwin_api.services import ledger
from labeltwin_api.services.upload_check import decode_upload
from labeltwin_api.services.workflow import WorkflowError
from labeltwin_api.storage import LocalArtifactStore

ENTITY = "artwork-compare:"
NOTICE = (
    "Advisory comparison of two files: it lists what differs, not whether a change is "
    "acceptable, and it is not an approval. Text is compared in the PDFs' text layers (no OCR); "
    "barcodes are decoded from the page images; graphics are compared pixel by pixel outside the "
    "text and the barcode. Page 1 of each file only."
)


def _released_pdf(session: Session, store: LocalArtifactStore, revision_id: str) -> bytes:
    rev = session.get(m.LabelRevision, revision_id)
    if rev is None:
        raise WorkflowError(404, "NOT_FOUND", f"revision {revision_id!r} not found")
    if rev.status not in ("RELEASED", "SUPERSEDED") or rev.sandbox or not rev.artifact_hash:
        raise WorkflowError(
            409,
            "NOT_RELEASED",
            f"revision {revision_id} is {rev.status}: only released (or superseded) LabelTwin "
            "artwork can stand for the approved version; upload the approved file instead",
        )
    return store.get(rev.artifact_hash, "pdf")


def compare(
    session: Session,
    store: LocalArtifactStore,
    user: m.User,
    revised_b64: str,
    approved_b64: str | None,
    approved_revision_id: str | None,
) -> dict[str, Any]:
    revised = decode_upload(revised_b64)
    source: dict[str, str | None]
    if approved_revision_id is not None:
        approved = _released_pdf(session, store, approved_revision_id)
        source = {"kind": "revision", "revision_id": approved_revision_id}
    else:
        assert approved_b64 is not None  # the request model requires exactly one source
        approved = decode_upload(approved_b64)
        source = {"kind": "upload", "revision_id": None}
    try:
        report = compare_artwork(approved, revised)
    except UploadError as exc:
        raise WorkflowError(422, "BAD_FILE", str(exc)) from exc
    result = report.as_dict()
    ledger.append(
        session,
        f"{ENTITY}{report.revised_sha256}",
        user.id,
        "ARTWORK_COMPARED",
        {
            "approved_sha256": report.approved_sha256,
            "revised_sha256": report.revised_sha256,
            "approved_revision_id": approved_revision_id,
            "verdict": report.verdict,
            "comparer_version": report.comparer_version,
            "change_codes": sorted({c.code for c in report.changes}),
            "note_codes": sorted({n.code for n in report.notes}),
        },
    )
    session.commit()
    return {
        **result,
        "approved_source": source,
        "approved_overlay_png_b64": base64.b64encode(report.approved_overlay_png).decode(),
        "revised_overlay_png_b64": base64.b64encode(report.revised_overlay_png).decode(),
        "notice": NOTICE,
    }
