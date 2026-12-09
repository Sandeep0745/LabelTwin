"""Source re-check: saved regulation text vs a newer saved version (FR-48, ADR-032). Advisory.

Offline only: both sides are files under data/sources/ (no network; live fetching is a separate,
unapproved step). The snapshots are read, never written. Labels affected are found by compiling
every variant as of today and keeping those whose obligations a flagged rule justifies; the old
labels are not read (invariant I-1). One SOURCE_RECHECKED ledger event per re-check.
"""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from labeltwin.rules.loader import PROPOSED_DIR, Dataset, load_proposed_rule
from labeltwin.rules.schema import Rule
from labeltwin.rules.source_recheck import (
    RecheckReport,
    Snapshot,
    SnapshotError,
    cited_clauses,
    list_versions,
    load_snapshot,
    recheck,
)
from labeltwin_api.db import models as m
from labeltwin_api.services import ledger
from labeltwin_api.services.upload_check import required_content
from labeltwin_api.services.workflow import WorkflowError

ENTITY = "source-recheck:"
NOTICE = (
    "On-request re-check of saved official text, not continuous monitoring: it compares the "
    "snapshot the rules cite with a newer saved version, clause by clause, and only for the "
    "clauses that were saved. A changed clause sends the rules citing it to review; nothing is "
    "changed automatically, and any rule fix goes through a governed change. Versions marked "
    "SIMULATED are demo text written for this prototype, not law."
)


def _proposed_rules(ds: Dataset) -> list[Rule]:
    folder = ds.root / PROPOSED_DIR
    return [load_proposed_rule(p.name, ds.root) for p in sorted(folder.glob("*.yaml"))]


def _citing(ds: Dataset, file_name: str) -> tuple[dict[str, tuple[str, ...]], set[str]]:
    """clause -> rule keys (active and proposed), and the set of proposed keys."""
    proposed = _proposed_rules(ds)
    refs = [(r.key, r.source.evidence_ref) for r in [*ds.rules, *proposed]]
    return cited_clauses(refs, file_name), {r.key for r in proposed}


def _cited(ds: Dataset, source: str) -> Snapshot:
    path = ds.root / "sources" / f"{source}.json"
    if not path.is_file():
        raise WorkflowError(404, "NOT_FOUND", f"no saved source {source!r}")
    try:
        return load_snapshot(path)
    except SnapshotError as exc:
        raise WorkflowError(422, "BAD_SNAPSHOT", str(exc)) from exc


def _versions(ds: Dataset, source: str) -> list[Snapshot]:
    try:
        return list_versions(ds.root / "sources", source)
    except SnapshotError as exc:
        raise WorkflowError(422, "BAD_SNAPSHOT", str(exc)) from exc


def list_sources(ds: Dataset) -> dict[str, Any]:
    sources = []
    for path in sorted((ds.root / "sources").glob("*.json")):
        source = path.stem
        snap = _cited(ds, source)
        citing, proposed = _citing(ds, path.name)
        clauses = {
            clause: {
                "active_rules": [k for k in citing.get(clause, ()) if k not in proposed],
                "proposed_rules": [k for k in citing.get(clause, ()) if k in proposed],
                "in_snapshot": clause in snap.excerpts,
            }
            for clause in sorted(set(snap.excerpts) | set(citing))
        }
        sources.append(
            {
                "source": source,
                **snap.summary(),
                "cited_clauses": clauses,
                "versions": [v.summary() for v in _versions(ds, source)],
            }
        )
    return {"sources": sources, "live_fetch": False, "notice": NOTICE}


def _affected(session: Session, ds: Dataset, rule_keys: set[str]) -> list[dict[str, Any]]:
    if not rule_keys:
        return []
    out = []
    variants = session.scalars(select(m.LabelVariant.id).order_by(m.LabelVariant.id)).all()
    for vid in variants:
        compiled = required_content(session, ds, vid, None).compiled
        elements: set[str] = set()
        rules: set[str] = set()
        for key, ob in compiled.obligations.items():
            hit = ob.justifications & rule_keys
            if hit:
                elements.add(key)
                rules |= hit
        unknown = {u.key for u in compiled.unresolved if u.key in rule_keys}
        if elements or unknown:
            out.append(
                {
                    "variant_id": vid,
                    "elements": sorted(elements),
                    "rules": sorted(rules | unknown),
                    "unresolved_rules": sorted(unknown),
                }
            )
    return out


def compare(
    session: Session, ds: Dataset, source: str, version: str | None
) -> tuple[RecheckReport, dict[str, Any]]:
    """The comparison alone, nothing written: the report, and its rules and labels for the API."""
    cited = _cited(ds, source)
    versions = _versions(ds, source)
    if not versions:
        raise WorkflowError(
            409,
            "NO_SAVED_VERSION",
            f"no newer saved version of {source}; fetching a live version is not enabled",
        )
    if version is None:
        compared = versions[-1]
    else:
        match = [v for v in versions if v.name == version]
        if not match:
            raise WorkflowError(404, "NOT_FOUND", f"no saved version {version!r} of {source}")
        compared = match[0]
    citing, proposed = _citing(ds, f"{source}.json")
    report: RecheckReport = recheck(cited, compared, citing)
    affected = _affected(session, ds, set(report.rules_to_review))
    return report, {
        **report.as_dict(),
        "source": source,
        "rules_to_review": [
            {
                "rule": key,
                "status": "PROPOSED" if key in proposed else "ACTIVE",
                "clauses": list(clauses),
            }
            for key, clauses in report.rules_to_review.items()
        ],
        "affected_labels": affected,
        "labels_affected": len(affected),
        "notice": NOTICE,
    }


def run(
    session: Session, ds: Dataset, user: m.User, source: str, version: str | None
) -> dict[str, Any]:
    report, out = compare(session, ds, source, version)
    cited, compared = report.cited, report.compared
    changed = [c.clause for c in report.changes if c.status not in ("UNCHANGED", "FORMAT_ONLY")]
    ledger.append(
        session,
        f"{ENTITY}{cited.source_id}",
        user.id,
        "SOURCE_RECHECKED",
        {
            "source": source,
            "cited_file": f"data/sources/{cited.name}",
            "cited_sha256": cited.recorded_sha256,
            "compared_file": f"data/sources/versions/{source}/{compared.name}",
            "compared_sha256": compared.recorded_sha256,
            "compared_provenance": compared.provenance,
            "verdict": report.verdict,
            "checker_version": report.checker_version,
            "finding_codes": sorted({f.code for f in report.findings}),
            "changed_clauses": changed,
            "rules_to_review": sorted(report.rules_to_review),
            "labels_affected": out["labels_affected"],
        },
    )
    session.commit()
    return out
