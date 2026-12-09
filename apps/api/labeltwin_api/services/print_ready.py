"""Print-ready PDF of a released label for the printer (scorecard phase 4, FR-81, ADR-053)."""

from sqlalchemy.orm import Session

from labeltwin.authoring.print_ready import BLEED_MM, build_print_ready, preflight
from labeltwin.domain.hashing import bytes_hash
from labeltwin_api import signing
from labeltwin_api.db import models as m
from labeltwin_api.services import governance as gov
from labeltwin_api.services import labels as lsvc
from labeltwin_api.services.workflow import WorkflowError
from labeltwin_api.storage import LocalArtifactStore

NOTICE = "Prototype - synthetic data - not for clinical use - no colour management, not PDF/X"


def print_ready(session: Session, store: LocalArtifactStore, rev_id: str) -> bytes:
    """Only a RELEASED revision, only its stored artwork, and only while no signature on it fails
    its check (an UNSIGNED approval from before ADR-052 is named on the sheet)."""
    rev = lsvc._revision(session, rev_id)
    if rev.status != "RELEASED":
        raise WorkflowError(409, "NOT_RELEASED", f"revision is {rev.status}; only RELEASED prints")
    if not rev.artifact_hash:
        raise WorkflowError(409, "NO_ARTWORK", "this revision has no artwork")
    label = store.get(rev.artifact_hash, "pdf")
    if bytes_hash(label) != rev.artifact_hash:
        raise WorkflowError(409, "STALE_ARTIFACT", "the stored artwork is not the released one")
    approvals = gov._approvals(session, rev.id)
    seen = [(a, signing.check(session, a)) for a in approvals]
    broken = [a.id for a, c in seen if c == "INVALID"]
    if broken:
        raise WorkflowError(
            409, "SIGNATURE_INVALID", "a signature does not match", {"broken": broken}
        )
    pf = preflight(label)
    if not pf.passed:
        raise WorkflowError(
            409, "PREFLIGHT_FAILED", "the artwork failed preflight", {"checks": pf.as_list()}
        )
    signers = []
    for a, c in seen:
        user = session.get(m.User, a.actor_id)
        name = user.display_name if user else a.actor_id
        signers.append(f"{a.role} {name} {a.decision} {a.signed_at:%Y-%m-%d %H:%M} UTC ({c})")
    return build_print_ready(
        label,
        [
            f"PRINT-READY PROOF  {rev.variant_id}  revision {rev.id}  RELEASED",
            f"artwork {rev.artifact_hash}",
            f"trim = label edge, bleed {BLEED_MM:g} mm (plain paper), crop marks outside the bleed",
            "preflight: " + ", ".join(c.code for c in pf.checks if c.passed),
            *(f"signed: {x}" for x in signers or ["none"]),
            NOTICE,
        ],
    )
