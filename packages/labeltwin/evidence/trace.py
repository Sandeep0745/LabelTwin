""" "Why am I here?" trace: element -> obligation -> rule -> source -> fact -> approval -> ECO
(PROJECT.md §3.7; FR-56; risk R11).

Built only from compiled obligations, the rule files and the recorded approvals, never from the
artwork itself. `missing_links()` lists every hop that is absent, so "trace complete" is a test,
not a claim.
"""

from collections.abc import Mapping, Sequence
from typing import Any

from labeltwin.authoring.slots import Slot
from labeltwin.compiler.model import CompiledSet
from labeltwin.rules.schema import Rule


def trace_element(
    slot: Slot,
    compiled: CompiledSet,
    facts: Mapping[str, Any],
    rules_by_key: Mapping[str, Rule],
    approvals: Sequence[Mapping[str, Any]],
    eco: Mapping[str, Any] | None,
    exception_id: str | None = None,
) -> dict[str, Any]:
    ob = compiled.obligations.get(slot.element_key)
    trace: dict[str, Any] = {
        "element": {
            "key": slot.element_key,
            "kind": slot.kind,
            "printed_text": slot.text,
            "phrase": (
                {"key": slot.phrase_key, "status": slot.phrase_status} if slot.phrase_key else None
            ),
            "symbol": (
                {"key": slot.symbol_key, "schematic_placeholder": slot.schematic}
                if slot.symbol_key
                else None
            ),
        },
        "obligation": None,
        "rules": [],
        "facts": [],
        "approvals": [dict(a) for a in approvals],
        "eco": dict(eco) if eco else None,
        "non_obligation_exception": exception_id if ob is None else None,
    }
    if ob is None:
        return trace
    trace["obligation"] = {
        "element_key": ob.element_key,
        "element_type": ob.element_type,
        "required_value": ob.required_value,
        "value_source": ob.value_source,
        "constraint": ob.constraint,
        "severity": ob.severity,
        "judgment_required": ob.judgment_required,
    }
    for rule_key, citation in ob.cited:
        rule = rules_by_key.get(rule_key)
        trace["rules"].append(
            {
                "rule": rule_key,
                "citation": citation,
                "title": rule.title if rule else None,
                "source": None
                if rule is None
                else {
                    "document_id": rule.source.document_id,
                    "url": rule.source.url,
                    "exact_clause": rule.source.exact_clause,
                    "evidence_ref": rule.source.evidence_ref,
                    "verified": rule.source.is_verified,
                    "verified_by": rule.source.verified_by,
                },
                "review": None
                if rule is None
                else {
                    "approved_by": rule.review.approved_by,
                    "reviewer_kind": rule.review.reviewer_kind,
                    "content_hash": rule.content_hash,
                },
            }
        )
    trace["facts"] = [{"key": k, "value": facts.get(k)} for k in ob.fact_keys]
    return trace


def missing_links(trace: Mapping[str, Any], *, require_eco: bool) -> list[str]:
    """Every absent hop of a released element's trace (empty list = complete)."""
    missing: list[str] = []
    key = trace["element"]["key"]
    if trace["obligation"] is None:
        if not trace.get("non_obligation_exception"):
            missing.append(f"{key}: neither an obligation nor an approved exception")
    else:
        if not trace["rules"]:
            missing.append(f"{key}: no justifying rule")
        for r in trace["rules"]:
            if not r["citation"] or r["source"] is None or not r["source"]["verified"]:
                missing.append(f"{key}: rule {r['rule']} lacks a verified source")
        if not trace["facts"]:
            missing.append(f"{key}: no facts recorded")
        for f in trace["facts"]:
            if f["value"] is None:
                missing.append(f"{key}: fact {f['key']} has no value")
    roles = {a.get("role") for a in trace["approvals"] if a.get("decision") == "APPROVE"}
    for role in ("RA", "QA"):
        if role not in roles:
            missing.append(f"{key}: no {role} approval")
    if require_eco and not trace.get("eco"):
        missing.append(f"{key}: no ECO record")
    return missing
