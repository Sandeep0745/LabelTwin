"""Validate directional approvals against the selected shelf artwork."""

from collections.abc import Callable
from itertools import permutations
from typing import Any

from sqlalchemy.orm import Session

from labeltwin_api.services import ledger


def approved_shelf_gate(
    session: Session,
    family_hash: str,
    proofs: dict[str, dict[str, Any]],
    proposal_id: str | None = None,
) -> Callable[[dict[str, str]], dict[str, Any]]:
    events = ledger.events_for(session, ["risk-decisions/" + family_hash])
    valid = ledger.verify(session).ok
    latest = {}
    for event in events:
        r = event["payload"]["result"]
        latest[r["forecast_hash"], r["policy_hash"]] = event
    shelves: dict[tuple[tuple[str, str], ...], list[dict[str, Any]]] = {}
    for event in latest.values():
        f, r = event["payload"]["forecast"], event["payload"]["result"]
        shelf = tuple(sorted((a["sku"], a["pdf_hash"]) for a in f["shelf"]))
        reasons = []
        if f.get("change") and f["change"]["proposal_id"] != proposal_id:
            reasons.append("CHANGE_SCOPE_MISMATCH")
        if r["verdict"] != "ACCEPT":
            reasons.append(r["verdict"])
        for kind, subject in [("policy", "policy_hash"), ("model", "forecast_hash")]:
            history = ledger.events_for(session, ["risk-" + kind + "/" + r[subject]])
            if (
                not history
                or history[-1]["event_type"] != "approve"
                or history[-1]["event_hash"] != r[kind + "_approval"]
            ):
                reasons.append(kind.upper() + "_APPROVAL_STALE")
        shelves.setdefault(shelf, []).append(
            dict(
                pair=tuple(a["sku"] for a in f["pair"]),
                reasons=reasons,
                event=event["event_hash"],
                change=f.get("change"),
                approvals={
                    k: r[k]
                    for k in (
                        "model_hash",
                        "forecast_hash",
                        "policy_hash",
                        "model_approval",
                        "policy_approval",
                    )
                },
            )
        )

    def check(layout: dict[str, str]) -> dict[str, Any]:
        shelf = tuple(sorted((s, proofs[k]["pdf_hash"]) for s, k in layout.items()))
        found = shelves.get(shelf, [])
        missing = set(permutations(layout, 2)) - {r["pair"] for r in found}
        reasons = {reason for r in found for reason in r["reasons"]}
        if missing or len(layout) != 6:
            reasons.add("MISSING_DIRECTIONAL_DECISIONS")
        if not valid:
            reasons.add("LEDGER_INVALID")
        return dict(
            selected_artwork=dict(shelf),
            accepted=not reasons,
            reasons=sorted(reasons),
            missing_pairs=sorted(missing),
            decision_events=[r["event"] for r in found],
            approval_records=[
                dict(
                    pair=r["pair"], decision_event=r["event"], change=r["change"], **r["approvals"]
                )
                for r in found
            ],
        )

    return check
