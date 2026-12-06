"""Evidence pack: a deterministic zip with a SHA-256 manifest (PROJECT.md §3.7; FR-55).

`build_pack(files)` writes every file plus `manifest.json` (sha256 and size of each file).
`verify_pack(zip_bytes)` recomputes the hashes and reports any mismatch, missing or extra file.
Zip entries use a fixed timestamp so identical content gives an identical pack hash.
"""

import io
import json
import zipfile
from collections.abc import Mapping
from typing import Any

from labeltwin.domain.hashing import bytes_hash, canonical_json

MANIFEST = "manifest.json"
_FIXED_TIME = (2026, 1, 1, 0, 0, 0)

LEGEND = {
    "BUILT": "Computed by running LabelTwin code on the inputs in this pack.",
    "SIMULATED": "Synthetic product data, simulated PLM/ERP records, demo users and demo "
    "approvals. Not a manufacturer record and not a regulatory e-signature.",
    "ROADMAP": "Not built: production e-signature validation (21 CFR Part 11), external "
    "ledger anchoring, licensed symbol artwork, qualified translations, human RA sign-off.",
}


def json_bytes(value: Any) -> bytes:
    """Readable but stable JSON (sorted keys) for files inside the pack."""
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode()


def build_pack(files: Mapping[str, bytes], meta: Mapping[str, Any]) -> bytes:
    if MANIFEST in files:
        raise ValueError("manifest.json is generated")
    manifest: dict[str, Any] = {
        "meta": dict(meta),
        "files": {
            name: {"sha256": bytes_hash(data), "bytes": len(data)}
            for name, data in sorted(files.items())
        },
    }
    manifest["manifest_content_hash"] = bytes_hash(canonical_json(manifest["files"]).encode())
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in [*sorted(files.items()), (MANIFEST, json_bytes(manifest))]:
            info = zipfile.ZipInfo(name, date_time=_FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, data)
    return buf.getvalue()


def verify_pack(data: bytes) -> list[str]:
    """Problems found (empty list = every file matches the manifest)."""
    problems: list[str] = []
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = set(z.namelist())
        if MANIFEST not in names:
            return ["manifest.json missing"]
        manifest = json.loads(z.read(MANIFEST))
        listed: dict[str, Any] = manifest.get("files", {})
        expected = bytes_hash(canonical_json(listed).encode())
        if manifest.get("manifest_content_hash") != expected:
            problems.append("manifest file list does not match its own content hash")
        for name, entry in sorted(listed.items()):
            if name not in names:
                problems.append(f"{name}: listed but missing")
            elif bytes_hash(z.read(name)) != entry["sha256"]:
                problems.append(f"{name}: hash mismatch")
        for extra in sorted(names - set(listed) - {MANIFEST}):
            problems.append(f"{extra}: not listed in the manifest")
    return problems
