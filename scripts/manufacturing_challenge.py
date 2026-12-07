"""Freeze, replay and score a blinded manufacturing challenge on the local VariantSafe line."""

import argparse
import base64
import csv
import getpass
import io
import json
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import httpx
import pymupdf
from PIL import Image

from labeltwin.domain.hashing import bytes_hash, canonical_json, content_hash
from labeltwin.evaluation.stats import rate
from labeltwin.evidence.pack import verify_pack
from labeltwin.governance.ledger import LedgerEvent, chain_hash
from labeltwin.manufacturing.identity import TESSDATA, ocr_text

SLOTS = ("pouch", "carton", "mock_product")
CLASSES = {
    "correct",
    "wrong_size",
    "wrong_outer",
    "wrong_product",
    "lot_mismatch",
    "expiry_mismatch",
    "unreadable",
    "stale_pouch_revision",  # ADR-037: pouch printed from content that is no longer in effect
}
SOURCES = {"digital", "printed_capture"}
LIMIT = 8 * 1024 * 1024
COLUMNS = ("case_id", "fault_class", "source", *SLOTS)
# Optional capture conditions for photographs of printed packs (7 Dec 2026). Recorded as given by
# whoever took the photo; never inferred from the image. Scored per condition in `metrics`.
CONDITION_COLUMNS = (
    "captured_by",
    "device",
    "lighting",
    "distance_cm",
    "rotation_deg",
    "blur",
    "glare",
    "obstruction",
)


def validate_manifest(m):
    if (
        m["version"] != 1
        or m["origin"] not in ("team_fixture", "independent")
        or not m["injector"].strip()
    ):
        raise ValueError("invalid challenge provenance")
    if not re.fullmatch(r"wo-[A-Za-z0-9_-]+", m["work_order_id"]) or not m["cases"]:
        raise ValueError("challenge needs a work order and at least one case")
    ids, inputs = set(), set()
    for c in m["cases"]:
        if (
            not c["case_id"].strip()
            or c["case_id"] in ids
            or c["fault_class"] not in CLASSES
            or c["source"] not in SOURCES
        ):
            raise ValueError("duplicate case ID or invalid case metadata")
        hashes = []
        for slot in SLOTS:
            ref = c["captures"][slot]
            if ref["kind"] not in ("png", "pdf") or not re.fullmatch(
                r"sha256:[a-f0-9]{64}", ref["hash"]
            ):
                raise ValueError("invalid capture reference")
            hashes.append(ref["hash"])
        if tuple(hashes) in inputs:
            raise ValueError("duplicate three-capture case")
        cond = c.get("conditions")
        if cond is not None and (
            not isinstance(cond, dict)
            or not set(cond) <= set(CONDITION_COLUMNS)
            or not all(isinstance(v, str) and len(v) <= 80 for v in cond.values())
        ):
            raise ValueError("invalid capture conditions")
        if cond and c["source"] != "printed_capture":
            raise ValueError("capture conditions describe printed captures only")
        ids.add(c["case_id"])
        inputs.add(tuple(hashes))


def freeze(csv_path, out, wo, injector, origin):
    assets = {}
    cases = []
    with csv_path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        header = tuple(reader.fieldnames or ())
        extra = header[len(COLUMNS) :]
        if header[: len(COLUMNS)] != COLUMNS or not set(extra) <= set(CONDITION_COLUMNS):
            raise ValueError(
                "expected CSV header "
                + ",".join(COLUMNS)
                + " [+ any of "
                + ",".join(CONDITION_COLUMNS)
                + "]"
            )
        for row in reader:
            c = {k: row[k] for k in COLUMNS[:3]}
            captures = {}
            for slot in SLOTS:
                path = (csv_path.parent / row[slot]).resolve()
                if (
                    not path.is_relative_to(csv_path.parent.resolve())
                    or not 0 < path.stat().st_size <= LIMIT
                ):
                    raise ValueError("capture outside challenge folder or size limit")
                kind = path.suffix.lower()[1:]
                data = path.read_bytes()
                if kind == "png":
                    with Image.open(io.BytesIO(data)) as im:
                        if im.format != "PNG":
                            raise ValueError("invalid PNG capture")
                        im.verify()
                elif kind == "pdf":
                    with pymupdf.open(stream=data, filetype="pdf") as doc:
                        if doc.needs_pass or len(doc) != 1:
                            raise ValueError("expected one readable PDF page")
                else:
                    raise ValueError("expected a PNG or PDF capture")
                digest = bytes_hash(data)
                captures[slot] = dict(kind=kind, hash=digest)
                assets[digest] = data
            cond = {k: row[k].strip() for k in extra if (row[k] or "").strip()}
            cases.append(dict(**c, captures=captures, **({"conditions": cond} if cond else {})))
    manifest = dict(version=1, work_order_id=wo, injector=injector, origin=origin, cases=cases)
    validate_manifest(manifest)
    buffer = io.BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as z:
        z.writestr("manifest.json", canonical_json(manifest))
        for digest, data in assets.items():
            z.writestr("captures/" + digest[7:], data)
    with out.open("xb") as stream:
        stream.write(buffer.getvalue())
    return content_hash(manifest)


def load(path, pin):
    assets = {}
    with ZipFile(path) as z:
        if len(z.namelist()) != len(set(z.namelist())):
            raise ValueError("duplicate archive member")
        m = json.loads(z.read("manifest.json"))
        validate_manifest(m)
        if content_hash(m) != pin:
            raise ValueError("frozen manifest hash mismatch")
        for c in m["cases"]:
            for ref in c["captures"].values():
                digest = ref["hash"]
                if digest in assets:
                    continue
                name = "captures/" + digest[7:]
                if z.getinfo(name).file_size > LIMIT:
                    raise ValueError("oversized capture")
                data = z.read(name)
                if bytes_hash(data) != digest:
                    raise ValueError("frozen capture hash mismatch")
                assets[digest] = data
    return m, assets


def replay(client, m, assets):
    pin = content_hash(m)
    wo = m["work_order_id"]
    response = client.get(f"/api/v1/work-orders/{wo}")
    response.raise_for_status()
    # Resume existing exact scans; a partial run can be retried.
    previous = [
        e["payload"]
        for e in response.json()["events"]
        if e["event_type"] in ("PAIR_ACCEPT", "PAIR_HOLD")
    ]
    for c in m["cases"]:
        case_hash = content_hash([pin, c["case_id"]])
        captures = c["captures"]
        hashes = {s: r["hash"] for s, r in captures.items()}
        if any(
            e.get("challenge_case_hash") == case_hash
            and e.get("input_hashes") == hashes
            and e["capture_source"] == c["source"]
            for e in previous
        ):
            continue
        body = {
            s: dict(kind=r["kind"], file_b64=base64.b64encode(assets[r["hash"]]).decode())
            for s, r in captures.items()
        }
        response = client.post(
            f"/api/v1/work-orders/{wo}/identity-scan",
            json=dict(**body, capture_source=c["source"], challenge_case_hash=case_hash),
        )
        response.raise_for_status()
        if (
            response.json()["input_hashes"] != hashes
            or response.json().get("challenge_case_hash") != case_hash
        ):
            raise ValueError("line checker received different inputs")


def baseline(texts, expected):
    reasons = []
    for side, key in (("pouch", "unit_gtin"), ("carton", "carton_gtin")):
        text = texts[side]
        fields = [
            ("gtin", r"\(01\)\s*(\d{14})(?!\d)", expected[key]),
            ("lot", r"\(10\)\s*([A-Za-z0-9-]+)", expected["lot"]),
            ("gauge", r"(?<![\w.,-])(\d{1,2})\s*Fr\b", str(expected["french_size"])),
        ]
        if expected["expiry_required"]:
            fields.append(("expiry", r"\(17\)\s*(\d{6})(?!\d)", expected["expiry_ai17"]))
        for field, pattern, wanted in fields:
            found = re.findall(pattern, text, re.I)
            if len(found) != 1 or found[0] != wanted:
                reasons.append(side + "_" + field)
    # A QR-only mock product has no human-readable identifier for OCR to check.
    tokens = re.findall(r"\bSKU\s*[:=]\s*([A-Za-z0-9_-]+)", texts["mock_product"], re.I)
    if tokens and tokens != [expected["sku"]]:
        reasons.append("mock_product_text")
    return dict(
        outcome="HOLD" if reasons else "ACCEPT",
        reasons=reasons,
        product_text_present=bool(tokens),
        ocr=texts,
    )


def metrics(rows):
    faults = [r for r in rows if r["fault_class"] != "correct"]
    correct = [r for r in rows if r["fault_class"] == "correct"]
    methods = {
        k: dict(
            detection_recall=rate(sum(r[k]["outcome"] == "HOLD" for r in faults), len(faults)),
            false_reject_rate=rate(sum(r[k]["outcome"] == "HOLD" for r in correct), len(correct)),
        )
        for k in ("line", "ocr")
    }
    diff = sum(
        int(r["line"]["outcome"] == "HOLD") - int(r["ocr"]["outcome"] == "HOLD") for r in faults
    )
    by_condition = {}
    for key in CONDITION_COLUMNS[2:]:
        groups = {}
        for r in rows:
            value = (r.get("conditions") or {}).get(key)
            if value:
                groups.setdefault(value, []).append(r)
        if groups:
            by_condition[key] = {
                v: dict(
                    cases=len(g),
                    line_correct=sum(
                        (x["line"]["outcome"] == "HOLD") == (x["fault_class"] != "correct")
                        for x in g
                    ),
                )
                for v, g in sorted(groups.items())
            }
    return dict(
        cases=len(rows),
        methods=methods,
        **({"by_capture_condition": by_condition} if by_condition else {}),
        recall_difference=diff / len(faults) if faults else None,
        paired_verdicts=dict(
            Counter(r["line"]["outcome"] + "/" + r["ocr"]["outcome"] for r in rows)
        ),
    )


def score(m, assets, evidence):
    issues = verify_pack(evidence)
    if issues:
        raise ValueError("invalid release evidence: " + str(issues))
    with ZipFile(io.BytesIO(evidence)) as z:
        events = json.loads(z.read("manufacturing/work_orders.json"))
    by_key = {}
    order = None
    for event in sorted(events, key=lambda e: e["seq"]):
        if event["entity_ref"] != "wo:" + m["work_order_id"]:
            continue
        record = LedgerEvent(
            **{
                k: event[k]
                for k in ("seq", "entity_ref", "actor_id", "event_type", "payload", "created_at")
            }
        )
        if chain_hash(event["previous_hash"], record) != event["event_hash"]:
            raise ValueError("invalid manufacturing ledger event hash")
        p = event["payload"]
        if event["event_type"] == "WORK_ORDER_CREATED":
            if order is not None:
                raise ValueError("duplicate work order")
            order = p
        elif event["event_type"] in ("PAIR_ACCEPT", "PAIR_HOLD") and set(p["input_hashes"]) == set(
            SLOTS
        ):
            key = (
                p.get("challenge_case_hash"),
                p["capture_source"],
                *(p["input_hashes"][s] for s in SLOTS),
            )
            by_key.setdefault(key, []).append(event)
    if not order or order["work_order_id"] != m["work_order_id"] or not order.get("contents"):
        raise ValueError("work order missing from evidence")

    @lru_cache(maxsize=32)
    def recognize(digest, kind):
        try:
            return ocr_text(assets[digest], kind)
        except (RuntimeError, OSError, ValueError):
            return ""

    rows = []
    pin = content_hash(m)
    missing = []
    for c in m["cases"]:
        hashes = {s: r["hash"] for s, r in c["captures"].items()}
        matches = by_key.get(
            (content_hash([pin, c["case_id"]]), c["source"], *(hashes[s] for s in SLOTS)), []
        )
        if not matches:
            missing.append(c["case_id"])
            continue
        event = matches[0]
        p = event["payload"]
        if (
            p["expected"] != order["contents"]
            or p["work_order_id"] != m["work_order_id"]
            or p["outcome"] not in ("ACCEPT", "HOLD")
            or event["event_type"] != "PAIR_" + p["outcome"]
        ):
            raise ValueError("inconsistent line evidence")
        texts = {s: recognize(r["hash"], r["kind"]) for s, r in c["captures"].items()}
        rows.append(
            dict(
                case_id=c["case_id"],
                fault_class=c["fault_class"],
                source=c["source"],
                conditions=c.get("conditions"),
                input_hashes=hashes,
                line=dict(
                    outcome=p["outcome"],
                    reasons=p["reasons"],
                    event_hash=event["event_hash"],
                    seq=event["seq"],
                    matching_events=len(matches),
                ),
                ocr=baseline(texts, order["contents"]),
            )
        )
    complete = not missing
    return dict(
        status="COMPLETE" if complete else "INCOMPLETE",
        manifest_hash=content_hash(m),
        evidence_hash=bytes_hash(evidence),
        work_order=m["work_order_id"],
        injector=m["injector"],
        origin=m["origin"],
        baseline_version="printed-hri-gauge-v1",
        renderer=pymupdf.VersionBind,
        ocr_language_hash=bytes_hash((TESSDATA / "eng.traineddata").read_bytes()),
        planned=len(m["cases"]),
        missing=missing,
        cases=rows,
        summary=metrics(rows) if complete else None,
        by_source={
            s: metrics([r for r in rows if r["source"] == s])
            for s in sorted({r["source"] for r in rows})
        }
        if complete
        else {},
        by_class={
            k: metrics([r for r in rows if r["fault_class"] == k])
            for k in sorted({r["fault_class"] for r in rows})
        }
        if complete
        else {},
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("freeze")
    f.add_argument("csv", type=Path)
    f.add_argument("out", type=Path)
    f.add_argument("--work-order", required=True)
    f.add_argument("--injector", required=True)
    f.add_argument("--origin", choices=["team_fixture", "independent"], required=True)
    for name in ("replay", "score"):
        p = sub.add_parser(name)
        p.add_argument("challenge", type=Path)
        p.add_argument("--pin", required=True)
        if name == "replay":
            p.add_argument("--port", type=int, default=8000)
            p.add_argument("--operator", default="operator")
        else:
            p.add_argument("evidence", type=Path)
    args = cli.parse_args()
    if args.cmd == "freeze":
        print(freeze(args.csv, args.out, args.work_order, args.injector, args.origin))
        return
    manifest, assets = load(args.challenge, args.pin)
    if args.cmd == "score":
        print(
            json.dumps(
                score(manifest, assets, args.evidence.read_bytes()), allow_nan=False, indent=2
            )
        )
    else:
        with httpx.Client(
            base_url=f"http://127.0.0.1:{args.port}",
            headers={"X-LabelTwin-CSRF": "1"},
            timeout=120,
            trust_env=False,
        ) as client:
            client.post(
                "/api/v1/auth/login", json=dict(user_id=args.operator, password=getpass.getpass())
            ).raise_for_status()
            replay(client, manifest, assets)


if __name__ == "__main__":
    main()
