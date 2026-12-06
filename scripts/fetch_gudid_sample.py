"""Fetch a small, reproducible public openFDA UDI (GUDID) sample with provenance metadata. FR-03.

Used only for real-world attribute *patterns* (PROJECT.md §7.1). These records are not our product
and supply no artwork, PLM history or label obligations.

Usage: uv run python scripts/fetch_gudid_sample.py
"""

import json
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

from labeltwin.domain.hashing import content_hash

ENDPOINT = "https://api.fda.gov/device/udi.json"
# openFDA needs literal quotes and '+' for spaces; percent-encoding the query returns HTTP 500.
QUERY = 'search=device_description:"central+venous+catheter"&limit=8'
KEEP = [
    "public_device_record_key",
    "public_version_date",
    "brand_name",
    "device_description",
    "is_rx",
    "is_otc",
    "mri_safety",
    "is_single_use",
    "has_lot_or_batch_number",
    "has_expiration_date",
    "has_serial_number",
    "is_labeled_as_nrl",
    "device_sizes",
    "sterilization",
    "product_codes",
    "identifiers",
    "gmdn_terms",
]
OUT = Path(__file__).resolve().parents[1] / "data" / "gudid_public_snapshots" / "cvc_sample.json"


def main() -> None:
    url = f"{ENDPOINT}?{QUERY}"
    req = urllib.request.Request(url, headers={"User-Agent": "labeltwin-prototype"})  # noqa: S310
    with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310  (fixed https URL)
        payload = json.load(resp)

    records = []
    for r in payload["results"]:
        rec = {k: r.get(k) for k in KEEP}
        for pc in rec.get("product_codes") or []:
            pc.pop("openfda", None)
        for g in rec.get("gmdn_terms") or []:
            g.pop("definition", None)
        records.append(rec)

    snapshot = {
        "provenance": "PUBLIC_VERIFIED_SOURCE",
        "purpose": "Attribute patterns only. Not LabelTwin products; no artwork or obligations.",
        "source": "openFDA device UDI API (FDA GUDID)",
        "query_url": url,
        "retrieved_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "openfda_last_updated": payload["meta"]["last_updated"],
        "total_matching_records": payload["meta"]["results"]["total"],
        "license": payload["meta"]["license"],
        "records_sha256": content_hash(records),
        "records": records,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n"
    OUT.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {len(records)} records -> {OUT} ({snapshot['records_sha256']})")


if __name__ == "__main__":
    main()
