"""Controlled pouch design selection. Candidate hashes bind the Studio proofs to released files."""

import base64
from datetime import UTC, datetime
from functools import cache
from typing import Any, Literal
from uuid import UUID

import pymupdf
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from labeltwin.compiler.model import RuleSet, VariantContext
from labeltwin.domain.hashing import content_hash
from labeltwin.domain.perception import Artwork, Digest
from labeltwin.evaluation.artwork_features import extract
from labeltwin.rules.loader import Dataset
from labeltwin.verification.verify import verify_label
from labeltwin_api.db import models as m
from labeltwin_api.seed import seed_skus
from labeltwin_api.services import governance, labels, ledger, sibling_impact
from labeltwin_api.services.base_state import design_family, starting_state
from labeltwin_api.services.changes import check_in_sync
from labeltwin_api.services.family_design import evaluate_family, inspect_layout
from labeltwin_api.services.workflow import WorkflowError, move_change
from labeltwin_api.storage import LocalArtifactStore

OPTIONS = ("original", "new_only", "both")


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    option: Literal["original", "new_only", "both", "family"]
    sibling: str
    reason: str = Field(min_length=1, max_length=1000)
    risk_family_hash: Digest | None = None
    comparison_hash: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")


def comparison(
    session: Session,
    ds: Dataset,
    store: LocalArtifactStore,
    pid: UUID,
    sibling: str,
    risk_family_hash: str | None = None,
) -> dict[str, Any]:
    proposal = sibling_impact.saved(session, str(pid))
    if not proposal:
        raise labels.LabelError("SKU proposal not found")
    reference = next(
        (s["proof"] for s in proposal["siblings"] if s["proof"]["sku"] == sibling), None
    )
    if not reference:
        raise labels.LabelError("sibling not found in proposal")
    if problems := check_in_sync(session, ds):
        raise WorkflowError(409, "DATASET_OUT_OF_SYNC", problems[0])
    on = datetime.now(UTC).date()
    start = starting_state(session, ds, ds.family.product_id, on)
    ctx = VariantContext(sibling, "unit", "US", "en")
    if start.label_revisions.get(ctx.variant_id) != reference["revision_id"]:
        raise WorkflowError(
            409, "STALE_DESIGN", "The sibling revision changed. Compare pouches again."
        )
    new = proposal["proposed_sku"]
    if session.get(m.Sku, new["id"]):
        raise WorkflowError(409, "SKU_EXISTS", "This SKU already has a design change.")
    rules = RuleSet.active(start.point.rules)
    originals = {s["proof"]["sku"]: s["proof"] for s in proposal["siblings"]}
    live = {
        sku.id: start.label_revisions.get(VariantContext(sku.id, "unit", "US", "en").variant_id)
        for sku in start.point.family.skus
    }
    if {s: r for s, r in live.items() if r} != {s: p["revision_id"] for s, p in originals.items()}:
        raise WorkflowError(
            409, "STALE_DESIGN", "Shelf membership or a released revision changed. Compare again."
        )
    originals[new["id"]] = proposal["candidate"]
    candidates = {}
    prefixes = {
        sku: ("new" if sku == new["id"] else "sibling" if sku == sibling else sku)
        for sku in originals
    }
    for style in ("original", "large", "extra"):
        prominent = style != "original"
        family = design_family(
            start.point.family,
            {
                "sku": new,
                "emphasize": list(originals) if prominent else [],
                "extra_large": list(originals) if style == "extra" else [],
            },
        )
        for sku, base in originals.items():
            key = prefixes[sku]
            a = labels.author(ds, family, rules, VariantContext(sku, "unit", "US", "en"), on)
            r = a.rendered
            proof_key = key + "_" + style
            if prominent and r is None:
                candidates[proof_key] = {
                    "sku": sku,
                    "variant_id": a.ctx.variant_id,
                    "pdf_hash": None,
                    "png_hash": None,
                    "header_pt": None,
                    "verdict": "LAYOUT_BLOCKED",
                    "blocking": [str(a.blocked_reason)],
                    "decoded": None,
                }
                continue
            if r is None:
                raise WorkflowError(409, "LAYOUT_BLOCKED", str(a.blocked_reason))
            if not prominent and base["pdf_hash"] != r.artifact_hash:
                raise WorkflowError(
                    409,
                    "STALE_DESIGN",
                    "Artwork has changed. Resolve outstanding changes and compare again.",
                )
            validation = verify_label(
                r.pdf,
                a.plan,
                r.layout,
                a.compiled,
                a.facts,
                labels.PRODUCTION,
                r.artifact_hash,
                known_symbols=[s.key for s in ds.library.symbols],
            )
            with pymupdf.open(stream=r.pdf, filetype="pdf") as doc:  # type: ignore[no-untyped-call]
                spans = sibling_impact.header_spans(doc[0])
                header_pt = float(spans[0]["size"]) if spans else None
                blockers = [f.message for f in validation.blocking()]
                identity = sibling_impact.IDENTITY.search(" ".join(span["text"] for span in spans))
                if not identity or tuple(map(int, identity.groups())) != (
                    base["french_size"],
                    base["length_cm"],
                    base["lumen_count"],
                ):
                    blockers.append("Printed identity differs from the proposal.")

            candidates[proof_key] = {
                "sku": sku,
                "variant_id": a.ctx.variant_id,
                "pdf_hash": store.put(r.pdf, "pdf"),
                "png_hash": store.put(r.png, "png"),
                "header_pt": header_pt,
                "verdict": "BLOCKED" if blockers else validation.verdict,
                "decoded": validation.decoded,
                "blocking": blockers,
                "facts_hash": a.compiled.facts_hash,
                "ruleset_hash": rules.hash,
                "phrase_hash": labels.phrase_hash(ds),
            }
    options = {}
    for name in OPTIONS:
        new_key = "new_original" if name == "original" else "new_large"
        sibling_key = "sibling_large" if name == "both" else "sibling_original"
        reopened = candidates[sibling_key]["pdf_hash"] != reference["pdf_hash"]
        options[name] = {"new": new_key, "sibling": sibling_key, "reopened": int(reopened)}
    keys = {
        s: tuple(prefix + "_" + style for style in ("original", "large", "extra"))
        for s, prefix in prefixes.items()
    }

    family_input_hash = content_hash(originals)

    @cache
    def measure(key: str) -> dict[str, Any]:
        proof = candidates[key]
        result = {
            "pdf_hash": proof["pdf_hash"],
            "header_pt": proof["header_pt"],
            "blocking": list(proof["blocking"]),
        }
        if not result["blocking"]:
            pdf = store.get(proof["pdf_hash"], "pdf")
            art = Artwork(**{k: proof[k] for k in Artwork.model_fields})
            try:
                features, _, _ = extract(
                    pdf,
                    art,
                    family_input_hash,
                    f"{originals[art.sku]['french_size']} Fr",
                )
                result.update(
                    {
                        name: features.values[name]
                        for name in ("ink_height_pt", "center_x", "center_y", "contrast_ratio")
                    }
                )
            except ValueError as exc:
                result["blocking"].append(str(exc))
        return result

    gate = None
    if risk_family_hash:
        from labeltwin_api.services.shelf_risk import approved_shelf_gate

        approval_gate = approved_shelf_gate(session, risk_family_hash, candidates, str(pid))
        gate = approval_gate
        registrations = ledger.events_for(session, ["change-forecast/" + risk_family_hash])
        if registrations:
            from labeltwin.domain.perception_risk import PairForecast
            from labeltwin.evaluation.artwork_features import Measurement
            from labeltwin_api.services.change_forecast import CandidateRequest, candidate

            binding = registrations[-1]["payload"]
            measured: dict[tuple[str, str], Measurement] = {}

            def predictive_gate(layout: dict[str, str]) -> dict[str, Any]:
                check = approval_gate(layout)
                if binding["proposal_id"] != str(pid):
                    return dict(check, accepted=False, reasons=["CHANGE_SCOPE_MISMATCH"])
                if any(candidates[k]["blocking"] for k in layout.values()):
                    return dict(check, accepted=False, reasons=["ARTWORK_BLOCKED"])
                projected = candidate(
                    dict(proposal_id=str(pid), proofs=candidates),
                    proposal,
                    store,
                    CandidateRequest(
                        layout=layout, model=binding["model"], lighting=binding["lighting"]
                    ),
                    measured,
                )
                forecasts = [PairForecast.model_validate(f) for f in projected["forecasts"]]
                expected = {f.digest() for f in forecasts}
                approved = {r["forecast_hash"] for r in check["approval_records"]}
                if expected != approved:
                    check["accepted"] = False
                    check["reasons"] = sorted(
                        set(check["reasons"]) | {"CANDIDATE_FORECAST_UNAPPROVED"}
                    )
                check["candidate_forecasts"] = [
                    dict(
                        pair=[a.sku for a in f.pair],
                        forecast_hash=f.digest(),
                        before_mean=f.change.before_mean if f.change else None,
                        after_mean=f.mean,
                        after_upper=f.q95,
                        paired_increase_lower=f.change.paired_increase_lower if f.change else None,
                    )
                    for f in forecasts
                ]
                return check

            gate = predictive_gate
    recommendation = evaluate_family(originals, keys, candidates, new["id"], measure, gate)
    for option in options.values():
        layout = {s: k[0] for s, k in keys.items()}
        layout.update({new["id"]: option["new"], sibling: option["sibling"]})
        trial = inspect_layout(layout, originals, candidates, measure, new["id"])
        option["family_conflicts"] = trial["conflicts"]
        option["blocked_skus"] = trial["blocked"]
        if gate:
            risk = gate(layout)
            if forecasts := risk.get("candidate_forecasts"):
                option["forecast_hashes"] = sorted(f["forecast_hash"] for f in forecasts)
            if not risk["accepted"]:
                option["blocked_skus"] = sorted(layout)
    report = {
        "family_search": recommendation,
        "risk_family_hash": risk_family_hash,
        "proposal_id": str(pid),
        "sibling": sibling,
        "base_revision": reference["revision_id"],
        "sku": new,
        "proofs": candidates,
        "options": options,
        "method": "deterministic header layouts",
    }
    return {**report, "comparison_hash": content_hash(report)}


def reviewed(session: Session, pid: UUID) -> dict[str, Any] | None:
    cr = session.get(m.ChangeRequest, f"chg-{pid.hex}")
    if cr is None:
        return None
    return {
        "change_id": cr.id,
        **cr.report_json["decision"],
        "revisions": [
            {"revision_id": r.id, "variant_id": r.variant_id, "status": r.status}
            for r in session.scalars(
                select(m.LabelRevision).where(
                    m.LabelRevision.change_request_id == cr.id, m.LabelRevision.sandbox.is_(False)
                )
            )
        ],
    }


def studio(
    session: Session,
    ds: Dataset,
    store: LocalArtifactStore,
    pid: UUID,
    sibling: str,
    risk_family_hash: str | None = None,
) -> dict[str, Any]:
    if decision := reviewed(session, pid):
        cr = session.get(m.ChangeRequest, decision["change_id"])
        assert cr is not None
        report = cr.report_json["comparison"]
    else:
        report = comparison(session, ds, store, pid, sibling, risk_family_hash)
    return {
        **report,
        "decision": decision,
        "images": {
            key: base64.b64encode(store.get(p["png_hash"], "png")).decode("ascii")
            for key, p in report["proofs"].items()
            if p["png_hash"]
        },
    }


def select_design(
    session: Session,
    ds: Dataset,
    store: LocalArtifactStore,
    pid: UUID,
    choice: Selection,
    user: m.User,
) -> dict[str, Any]:
    if prior := reviewed(session, pid):
        if all(prior.get(k) == v for k, v in choice.model_dump().items()):
            return prior
        raise WorkflowError(409, "ALREADY_SELECTED", "A design has already been selected.")
    report = comparison(session, ds, store, pid, choice.sibling, choice.risk_family_hash)
    if report["comparison_hash"] != choice.comparison_hash:
        raise WorkflowError(409, "STALE_DESIGN", "Reload the comparison before selecting artwork.")
    proofs = report["proofs"]
    sku_spec = report["sku"]
    if choice.option == "family":
        search = report["family_search"]
        if search["status"] != "RECOMMEND":
            raise WorkflowError(
                409,
                "FAMILY_ESCALATION",
                "No verified layout. Inspect the recorded exclusions and limits.",
            )
        layout = search["layout"]
        changed = [sku_spec["id"], *search["reopened"]]
        chosen = [proofs[layout[s]] for s in changed]
        emphasize = [s for s in changed if layout[s].endswith(("_extra", "_large"))]
    else:
        option = report["options"][choice.option]
        layout = {p["sku"]: k for k, p in proofs.items() if k.endswith("_original")}
        layout.update({sku_spec["id"]: option["new"], choice.sibling: option["sibling"]})
        chosen = [proofs[option["new"]]]
        if option["reopened"]:
            chosen.append(proofs[option["sibling"]])
        if option["blocked_skus"]:
            raise WorkflowError(
                409,
                "DESIGN_BLOCKED",
                "A proof in this family layout has blocking verification findings.",
            )
        if option["family_conflicts"]:
            raise WorkflowError(
                409, "FAMILY_CONFLICT", "This layout leaves a header-size conflict on the shelf."
            )
        emphasize = [p["sku"] for p in chosen] if choice.option != "original" else []
    spec = {
        "sku": sku_spec,
        "emphasize": emphasize,
        "extra_large": [
            s for s in emphasize if choice.option == "family" and layout[s].endswith("_extra")
        ],
    }
    accepted = {p["variant_id"]: p["pdf_hash"] for p in chosen}
    decision = {
        **choice.model_dump(),
        "actor": user.id,
        "reopened": len(chosen) - 1,
        "accepted_hashes": accepted,
        "selected_layout": layout,
        "rejected_options": [k for k in OPTIONS if k != choice.option],
    }
    if choice.option == "family":
        for group in report["family_search"]["groups"]:
            for trial in group["alternatives"]:
                if trial["layout"] == layout and trial.get("risk", {}).get("candidate_forecasts"):
                    decision["forecast_hashes"] = sorted(
                        f["forecast_hash"] for f in trial["risk"]["candidate_forecasts"]
                    )
    elif hashes := report["options"][choice.option].get("forecast_hashes"):
        decision["forecast_hashes"] = hashes
    impact = {
        "comparison": report,
        "decision": decision,
        "affected": [{"variant_id": v} for v in accepted],
    }
    cr = m.ChangeRequest(
        id=f"chg-{pid.hex}",
        product_id=ds.family.product_id,
        change_type="pouch_design",
        baseline_revision=ds.baseline.revision,
        proposed_json=spec,
        effective_at=datetime.now(UTC),
        author_id=user.id,
        status="SIMULATED",
        before_ruleset_hash=chosen[0]["ruleset_hash"],
        after_ruleset_hash=chosen[0]["ruleset_hash"],
        impact_hash=content_hash(impact),
        report_json=impact,
        where_used_json={},
    )
    governance._check_change_order(session, cr)
    family = design_family(ds.family, spec)
    sku = family.sku(sku_spec["id"])
    try:
        session.add(cr)
        seed_skus(session, family, [sku], "SYNTH-CVC-7020", f"sku-proposal:{pid}")
        vid = chosen[0]["variant_id"]
        session.add(
            m.LabelVariant(
                id=vid,
                sku_id=sku.id,
                pack_level_id=f"{sku.id}:unit",
                jurisdiction="US",
                language="en",
                template_key=ds.templates["unit"].key,
            )
        )
        session.flush()
        move_change(session, cr, "IMPACT_CONFIRMED", user.id, "DESIGN_SELECTED", decision)
        eco_id = f"eco-{pid.hex}"
        session.add(
            m.EcoRecord(
                id=eco_id,
                change_request_id=cr.id,
                expected_impact_hash=cr.impact_hash,
                status="OPEN",
                opened_by=user.id,
            )
        )
        ledger.append(session, f"change:{cr.id}", user.id, "ECO_OPENED", {"eco_id": eco_id})
        labels.draft(session, ds, store, list(accepted), cr.id, user.id)
    except IntegrityError as exc:
        session.rollback()
        raise WorkflowError(
            409, "CONCURRENT_SELECTION", "Reload the saved design decision."
        ) from exc
    result = reviewed(session, pid)
    assert result is not None
    return result
