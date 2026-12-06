"""Generate and evaluate synthetic 7 Fr/9 Fr pouch-to-carton captures on a temporary database."""

import argparse
import base64
import csv
import io
import json
import tempfile
import zipfile
from datetime import UTC, date, datetime
from pathlib import Path

import demo_check as dc
import manufacturing_challenge as challenge
import zxingcpp
from demo_line_check import Demo
from PIL import Image, ImageDraw, ImageFilter, ImageOps
from sqlalchemy.orm import Session

from labeltwin.authoring.barcode import render_gs1_datamatrix
from labeltwin.authoring.render import pdf_to_png
from labeltwin.compiler.model import RuleSet, VariantContext
from labeltwin.domain.enums import Role
from labeltwin.evidence.pack import verify_pack
from labeltwin.manufacturing.identity import mock_token_png
from labeltwin.manufacturing.linecheck import decode_pack
from labeltwin.rules.loader import load_dataset
from labeltwin_api.auth import hash_password
from labeltwin_api.config import REPO_ROOT
from labeltwin_api.db import models as m
from labeltwin_api.services.labels import author
from labeltwin_api.services.sibling_impact import PouchProposal, proposed_family

SKU = "CVC-7020-20-1L"


def capture(pdf, obscure=False):
    with Image.open(io.BytesIO(pdf_to_png(pdf, dpi=240))) as raster:
        page = raster.convert("RGB")
    if obscure:
        ImageDraw.Draw(page).rectangle((0, page.height // 3, page.width, page.height), fill="gray")
    page = ImageOps.expand(page, border=32, fill="gray").rotate(3, expand=True, fillcolor="gray")
    buf = io.BytesIO()
    page.filter(ImageFilter.GaussianBlur(0.5)).save(buf, "PNG")
    return buf.getvalue()


def expiry_capture(pdf, expiry, lot=None):
    # Replace only the DataMatrix pixels on an upright raster of the original proof.
    image = Image.open(io.BytesIO(pdf_to_png(pdf, dpi=240))).convert("RGB")
    (dm,) = zxingcpp.read_barcodes(image, formats=zxingcpp.BarcodeFormat.DataMatrix)
    elements = decode_pack(pdf, "pdf").product
    hri = (
        f"(01){elements['01']}"
        + (f"(17){expiry}" if expiry else "")
        + f"(10){lot or elements['10']}"
    )
    png = render_gs1_datamatrix(hri, check_gs1=expiry != "281399").png
    box = dm.position
    x, y = box.top_left.x, box.top_left.y
    w, h = box.bottom_right.x - x + 1, box.bottom_right.y - y + 1
    image.paste(
        Image.open(io.BytesIO(png)).resize((w + 4, h + 4), Image.Resampling.NEAREST), (x - 2, y - 2)
    )
    buf = io.BytesIO()
    image.save(buf, "PNG")
    return buf.getvalue()


def identity_cases(out, client, wo, proofs, wrong_sku, upload):
    for name, sku in [("token-7fr", SKU), ("token-9fr", wrong_sku)]:
        (out / f"{name}.png").write_bytes(mock_token_png(sku))
    for name, side, date_value in [
        ("pouch-later", "pouch-7fr", "291130"),
        ("carton-later", "carton-7fr", "291130"),
        ("pouch-missing-date", "pouch-7fr", None),
        ("carton-invalid-date", "carton-7fr", "281399"),
    ]:
        (out / f"{name}.png").write_bytes(expiry_capture(proofs[side], date_value))
    # Same valid 7 Fr barcode and lot, but the visible top of the pouch says 9 Fr.
    pouch = Image.open(io.BytesIO(pdf_to_png(proofs["pouch-7fr"], dpi=240))).convert("RGB")
    donor = Image.open(io.BytesIO(pdf_to_png(proofs["pouch-9fr"], dpi=240)))
    rect = (0, 0, pouch.width, pouch.height // 4)
    clean = pouch.copy()
    ImageDraw.Draw(clean).rectangle(rect, fill="white")
    clean.save(out / "pouch-blank-header.png")
    pouch.paste(donor.crop(rect), (0, 0))
    pouch.save(out / "pouch-printed-9fr.png")
    cases = [
        ("correct", "pouch-7fr", "carton-7fr", "token-7fr", []),
        (
            "different_expiries",
            "pouch-later",
            "carton-7fr",
            "token-7fr",
            ["POUCH_EXPIRY_MISMATCH", "CROSS_LEVEL_EXPIRY_MISMATCH"],
        ),
        (
            "both_wrong_expiry",
            "pouch-later",
            "carton-later",
            "token-7fr",
            ["POUCH_EXPIRY_MISMATCH", "CARTON_EXPIRY_MISMATCH"],
        ),
        (
            "missing_expiry",
            "pouch-missing-date",
            "carton-7fr",
            "token-7fr",
            ["POUCH_EXPIRY_MISSING"],
        ),
        (
            "invalid_expiry",
            "pouch-7fr",
            "carton-invalid-date",
            "token-7fr",
            ["CARTON_EXPIRY_UNREADABLE"],
        ),
        ("wrong_product", "pouch-7fr", "carton-7fr", "token-9fr", ["MOCK_PRODUCT_SKU_MISMATCH"]),
        ("wrong_print", "pouch-printed-9fr", "carton-7fr", "token-7fr", ["POUCH_GAUGE_MISMATCH"]),
        ("missing_print", "pouch-blank-header", "carton-7fr", "token-7fr", ["POUCH_GAUGE_RESCAN"]),
        ("unreadable_token", "pouch-7fr", "carton-7fr", "pouch-obscured", ["MOCK_PRODUCT_RESCAN"]),
    ]
    results = {}
    for name, inner, outer, token, expected in cases:
        response = client.post(
            f"/api/v1/work-orders/{wo}/identity-scan",
            json={
                "pouch": upload(inner),
                "carton": upload(outer),
                "mock_product": upload(token),
                "capture_source": "digital",
            },
        )
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["outcome"] == ("HOLD" if expected else "ACCEPT"), (name, result)
        assert set(result["reasons"]) == set(expected), (name, result)
        results[name] = result
    return results


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--challenge", action="store_true", help="Freeze and score the paired OCR comparison"
    )
    args = cli.parse_args()
    dc._offline()
    out = REPO_ROOT / "artifacts/pair_check" / datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True)
    ds = load_dataset()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        client, engine = dc._app(Path(tmp), ds)
        try:
            with Session(engine) as s:
                s.add(
                    m.User(
                        id="operator",
                        role=Role.OPERATOR,
                        display_name="Demo operator",
                        password_hash=hash_password(dc.PASSWORD),
                    )
                )
                s.commit()
            with client as c:
                demo = Demo(c)
                shelf = f"{SKU}:shelf:US-en"
                demo.release_change(dc.DEMO_A, "2026-11-20T00:00:00Z", shelf)
                demo.login("engineer")
                response = c.post(
                    "/api/v1/work-orders",
                    json=dict(
                        sku=SKU,
                        pack_level="shelf",
                        market="US",
                        language="en",
                        lot="DEMO-LOT-001",
                        effective_date="2026-11-21",
                    ),
                )
                assert response.status_code == 201, response.text
                wo = response.json()["work_order_id"]
                carton = demo.print_job(wo)
                # ADR-037: the released 7 Fr pouch is printed from ITS work order, so it carries the
                # unit revision code (Demo A released pouch and carton together).
                demo.login("engineer")
                unit_wo = c.post(
                    "/api/v1/work-orders",
                    json=dict(
                        sku=SKU,
                        pack_level="unit",
                        market="US",
                        language="en",
                        lot="DEMO-LOT-001",
                        effective_date="2026-11-21",
                    ),
                )
                assert unit_wo.status_code == 201, unit_wo.text
                family = proposed_family(
                    ds.family,
                    PouchProposal(french_size=9, length_cm=20, lumen_count=1),
                    ds.baseline.revision,
                )
                proofs = {
                    "carton-7fr": carton,
                    "pouch-7fr": demo.print_job(unit_wo.json()["work_order_id"]),
                }
                # 'pouch-7fr-prechange' is the E8 rehearsal's control pouch: rendered from the facts
                # BEFORE Demo A (MR Unsafe), with no revision code. 'pouch-9fr' is the unreleased
                # proposed sibling.
                for name, sku in [
                    ("pouch-7fr-prechange", SKU),
                    ("pouch-9fr", family.skus[-1].id),
                ]:
                    artwork = author(
                        ds,
                        family,
                        RuleSet.active(ds.rules),
                        VariantContext(sku, "unit", "US", "en"),
                        date(2026, 11, 21),
                    )
                    assert artwork.rendered, artwork.blocked_reason
                    proofs[name] = artwork.rendered.pdf
                for name, pdf in proofs.items():
                    (out / f"{name}.pdf").write_bytes(pdf)
                    (out / f"{name}.png").write_bytes(capture(pdf))
                (out / "pouch-obscured.png").write_bytes(capture(proofs["pouch-7fr"], True))

                def upload(name):
                    return {
                        "kind": "png",
                        "file_b64": base64.b64encode((out / f"{name}.png").read_bytes()).decode(),
                    }

                results = {}
                for name, expected in [
                    ("pouch-7fr", set()),
                    ("pouch-9fr", {"POUCH_GTIN_MISMATCH", "POUCH_REVISION_CODE_MISSING"}),
                    ("pouch-obscured", {"POUCH_RESCAN", "POUCH_REVISION_CODE_MISSING"}),
                    ("pouch-7fr-prechange", {"POUCH_REVISION_CODE_MISSING"}),
                ]:
                    r = c.post(
                        f"/api/v1/work-orders/{wo}/pair-scan",
                        json={
                            "pouch": upload(name),
                            "carton": upload("carton-7fr"),
                            "capture_source": "digital",
                        },
                    )
                    assert r.status_code == 200, r.text
                    result = r.json()
                    assert result["outcome"] == ("HOLD" if expected else "ACCEPT"), result
                    assert set(result["reasons"]) == expected, result
                    results[name] = result
                if args.challenge:
                    for name, sku in [("token-7fr", SKU), ("token-9fr", family.skus[-1].id)]:
                        (out / f"{name}.png").write_bytes(mock_token_png(sku))
                    (out / "pouch-lot.png").write_bytes(
                        expiry_capture(proofs["pouch-7fr"], "281130", "OTHER-LOT")
                    )
                    (out / "pouch-later.png").write_bytes(
                        expiry_capture(proofs["pouch-7fr"], "291130")
                    )
                    manifest = out / "challenge.csv"
                    with manifest.open("w", encoding="utf-8", newline="") as stream:
                        writer = csv.writer(stream)
                        writer.writerow(challenge.COLUMNS)
                        for name, pouch_name, carton_name, token_name in [
                            ("correct", "pouch-7fr", "carton-7fr", "token-7fr"),
                            ("wrong_size", "pouch-9fr", "carton-7fr", "token-7fr"),
                            ("wrong_outer", "pouch-7fr", "pouch-7fr", "token-7fr"),
                            ("wrong_product", "pouch-7fr", "carton-7fr", "token-9fr"),
                            ("lot_mismatch", "pouch-lot", "carton-7fr", "token-7fr"),
                            ("expiry_mismatch", "pouch-later", "carton-7fr", "token-7fr"),
                            ("unreadable", "pouch-obscured", "carton-7fr", "token-7fr"),
                            (
                                "stale_pouch_revision",
                                "pouch-7fr-prechange",
                                "carton-7fr",
                                "token-7fr",
                            ),
                        ]:
                            writer.writerow(
                                [
                                    name,
                                    name,
                                    "digital",
                                    *[n + ".png" for n in (pouch_name, carton_name, token_name)],
                                ]
                            )
                    frozen = out / "challenge.zip"
                    pin = challenge.freeze(manifest, frozen, wo, "stage8-generator", "team_fixture")
                    data, assets = challenge.load(frozen, pin)
                    challenge.replay(c, data, assets)
                identity = identity_cases(out, c, wo, proofs, family.skus[-1].id, upload)
                demo.login("qa")
                rid = response.json()["expected_revision_id"]
                evidence = c.get(f"/api/v1/evidence/{rid}/download").content
                assert verify_pack(evidence) == []
                with zipfile.ZipFile(io.BytesIO(evidence)) as archive:
                    history = json.loads(archive.read("manufacturing/work_orders.json"))
                    assert [e["payload"] for e in history[-len(identity) :]] == list(
                        identity.values()
                    )
                (out / "carton-release-evidence.zip").write_bytes(evidence)
                if args.challenge:
                    comparison = challenge.score(data, assets, evidence)
                    assert comparison["status"] == "COMPLETE"
                    (out / "comparison.json").write_text(
                        json.dumps(comparison, indent=2), encoding="utf-8"
                    )
                events = c.get(f"/api/v1/work-orders/{wo}").json()["events"]
                assert [e["event_type"] for e in events][1:5] == [
                    "PAIR_ACCEPT",
                    "PAIR_HOLD",
                    "PAIR_HOLD",
                    "PAIR_HOLD",
                ]
                chain = c.get("/api/v1/audit/verify-chain").json()
                assert chain["ok"]
                (out / "results.json").write_text(
                    json.dumps(
                        {
                            "capture_method": (
                                "Rendered PDFs rotated 3 degrees and blurred. "
                                "Third pouch partially obscured."
                            ),
                            "results": results,
                            "identity_checks": identity,
                            "events": events,
                            "chain": chain,
                        },
                        indent=2,
                    )
                )
        finally:
            engine.dispose()
    print(out)


if __name__ == "__main__":
    main()
