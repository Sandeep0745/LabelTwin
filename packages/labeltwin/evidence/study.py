"""Resolve a printed study to immutable proof members in a released design evidence pack."""

import io
import json
import zipfile
from pathlib import Path
from typing import Any

from labeltwin.domain.hashing import bytes_hash, content_hash
from labeltwin.evidence.pack import verify_pack

StudyInputs = tuple[dict[str, Any], dict[str, bytes]]


def release_stimuli(path: Path, sibling: str | None = None) -> StudyInputs:
    data = path.read_bytes()
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as pack:
            if len(set(pack.namelist())) != len(pack.namelist()) or verify_pack(data):
                raise ValueError("Release evidence manifest verification failed")
            return resolve(pack, bytes_hash(data), sibling)
    except (KeyError, StopIteration, TypeError, zipfile.BadZipFile) as exc:
        raise ValueError(f"Incomplete or invalid design release evidence: {exc}") from exc


def resolve(pack: zipfile.ZipFile, digest: str, sibling: str | None) -> StudyInputs:
    def read(name: str) -> Any:
        return json.loads(pack.read(name))

    rev = read("revision.json")
    change = read("change/change_request.json")
    comp = read("design/comparison.json")
    decision = read("design/decision.json")
    accepted = decision["accepted_hashes"]
    revision_pdf = bytes_hash(pack.read("artwork/label.pdf"))
    if (
        rev["sandbox"]
        or rev["status"] != "RELEASED"
        or change["status"] != "RELEASED"
        or rev["change_request_id"] != change["change_id"]
        or revision_pdf != rev["artifact_hash"]
        or revision_pdf != accepted.get(rev["variant_id"])
        or decision != change["impact"]["decision"]
        or comp != change["impact"]["comparison"]
        or decision["comparison_hash"] != comp["comparison_hash"]
        or comp["comparison_hash"]
        != content_hash({k: v for k, v in comp.items() if k != "comparison_hash"})
    ):
        raise ValueError("A completed release matching the selected design is required")
    proposal = next(
        e["payload"]
        for e in read("audit/ledger_excerpt.json")
        if e["event_type"] == "SIBLING_IMPACT_PROPOSED"
        and e["payload"]["proposal_id"] == comp["proposal_id"]
    )
    identities = {
        p["sku"]: p for p in [proposal["candidate"], *(s["proof"] for s in proposal["siblings"])]
    }
    proofs = comp["proofs"]
    originals = {p["sku"]: k for k, p in proofs.items() if k.endswith("_original")}
    new = comp["sku"]["id"]
    selected = originals.copy()
    if decision["option"] == "family":
        search = comp["family_search"]
        if search["status"] != "RECOMMEND" or set(search["layout"]) != set(originals):
            raise ValueError("Family decision has no complete selected layout")
        selected = search["layout"]
    else:
        option = comp["options"][decision["option"]]
        selected[new] = option["new"]
        selected[decision["sibling"]] = option["sibling"]
    sibling = sibling or decision["sibling"]
    if sibling == new or sibling not in originals:
        raise ValueError("Study sibling must be a distinct existing pouch in this comparison")
    sources, files, family = {}, {}, {}

    def source(sku: str, key: str) -> tuple[dict[str, Any], bytes]:
        p = proofs[key]
        member = f"design/proofs/{key}.pdf"
        pdf = pack.read(member)
        if p["sku"] != sku or p["blocking"] or bytes_hash(pdf) != p["pdf_hash"]:
            raise ValueError(f"Artwork differs from verified proof for {sku}")
        return {
            "sku": sku,
            "variant_id": p["variant_id"],
            "member": member,
            "pdf_hash": p["pdf_hash"],
            "header_pt": p["header_pt"],
        }, pdf

    expected = {}
    for sku, key in selected.items():
        info, _ = source(sku, key)
        original, _ = source(sku, originals[sku])
        if original["pdf_hash"] != identities[sku]["pdf_hash"]:
            raise ValueError(f"Original proof differs from proposal for {sku}")
        family[sku] = info
        if sku == new or info["pdf_hash"] != original["pdf_hash"]:
            expected[info["variant_id"]] = info["pdf_hash"]
    if accepted != expected:
        raise ValueError("Selected layout differs from the accepted artwork hashes")

    def identity(sku: str) -> str:
        p = identities[sku]
        if p.get("identity_text"):
            return str(p["identity_text"])
        return f"{p['french_size']} Fr, {p['length_cm']} cm, {p['lumen_count']}-lumen"

    def add(name: str, sku: str, key: str) -> str:
        sources[name], files[name] = source(sku, key)
        return name

    pair = []
    for idx, sku in enumerate((sibling, new), 1):
        pair.append(
            {
                "target": sku,
                "prompt": f"Pick the {identity(sku)} pouch.",
                "original": add(f"original-{idx}.pdf", sku, originals[sku]),
                "variantsafe": add(f"selected-{idx}.pdf", sku, selected[sku]),
                "designer": f"designer-{idx}.pdf",
                "return_file": f"pouch-{idx}.pdf",
            }
        )
    if pair[0]["prompt"] == pair[1]["prompt"]:
        raise ValueError("These pouches require distinct printed target identities")
    # Choose a clearly different length/lumen combination if available in the evidence.
    other = sorted(
        (s for s in originals if s not in (sibling, new)),
        key=lambda s: (
            -sum(
                identities[s].get(k) != identities[new].get(k) for k in ("length_cm", "lumen_count")
            ),
            s,
        ),
    )
    control = {"target": sibling, "file": pair[0]["original"], "direction_only": True}
    if other and any(
        identities[other[0]].get(k) != identities[new].get(k) for k in ("length_cm", "lumen_count")
    ):
        sku = other[0]
        control = {
            "target": sku,
            "file": add("orientation.pdf", sku, originals[sku]),
            "prompt": f"Pick the {identity(sku)} pouch.",
        }
    binding = {
        "version": 1,
        "release_sha256": digest,
        "revision_id": rev["revision_id"],
        "change_id": change["change_id"],
        "family": proposal["product_id"],
        "decision": decision,
        "family_layout": family,
        "pair": pair,
        "control": control,
        "sources": sources,
    }
    return binding, files
