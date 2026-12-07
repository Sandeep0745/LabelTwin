"""Review fix 7 (ADR-025): simulated line-side check. A current pack is accepted; a pack printed
from a superseded revision is held even though its GS1 product barcode still matches; both
outcomes are in the hash-chained audit trail. Never presented as real line clearance."""

import base64
from typing import Any

import pymupdf

from labeltwin.authoring.render import pdf_to_png
from labeltwin.manufacturing.identity import mock_token_png
from tests.integration.conftest import Env
from tests.integration.test_rolling_baseline import (
    LATER,
    approve_and_release,
    commit_and_draft,
    release_all_of_a,
    simulate,
)

VARIANT = {"sku": "CVC-7020-15-1L", "pack_level": "unit", "market": "US", "language": "en"}
VID = "CVC-7020-15-1L:unit:US-en"
DEMO_B = {"type": "facts", "skus": "all", "set": {"rx_device": False}}


def work_order(e: Env, effective: str, lot: str = "DEMO-LOT-001", **kw: Any) -> Any:
    e.as_user("engineer")
    return e.c.post(
        "/api/v1/work-orders", json={**VARIANT, "lot": lot, "effective_date": effective, **kw}
    )


def print_job(e: Env, wo: str) -> bytes:
    e.as_user("operator")
    r = e.c.get(f"/api/v1/work-orders/{wo}/print-job.pdf")
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf", r.text
    return r.content


def scan(e: Env, wo: str, data: bytes, kind: str = "pdf") -> dict[str, Any]:
    e.as_user("operator")
    r = e.c.post(
        f"/api/v1/work-orders/{wo}/scan",
        json={"file_b64": base64.b64encode(data).decode(), "kind": kind},
    )
    assert r.status_code == 200, r.text
    body: dict[str, Any] = r.json()
    return body


def codes(result: dict[str, Any]) -> set[str]:
    return {x["code"] for x in result["reasons"]}


def same_sku_levels(revs: dict[str, str], sku: str = VARIANT["sku"]) -> list[str]:
    """Every pack level of one SKU, US-en, drafted by a change (ADR-037 release set)."""
    return [r for v, r in revs.items() if v.startswith(f"{sku}:") and v.endswith(":US-en")]


def upload(pdf: bytes) -> dict[str, str]:
    return {"kind": "pdf", "file_b64": base64.b64encode(pdf).decode()}


def pair(e: Env, wo: str, pouch: bytes, carton: bytes) -> dict[str, Any]:
    e.as_user("operator")
    body = {"pouch": upload(pouch), "carton": upload(carton), "capture_source": "digital"}
    r = e.c.post(f"/api/v1/work-orders/{wo}/pair-scan", json=body)
    assert r.status_code == 200, r.text
    result: dict[str, Any] = r.json()
    return result


def test_current_pack_accepted_superseded_pack_held(env: Env) -> None:
    _, a_revs = release_all_of_a(env)
    r1 = a_revs[VID]

    # Work order 1 pins revision R1 (A's released artwork for this pack).
    wo1 = work_order(env, "2026-11-21")
    assert wo1.status_code == 201, wo1.text
    wo1_body = wo1.json()
    assert wo1_body["expected_revision_id"] == r1 and wo1_body["simulated"] is True
    old_pack = print_job(env, wo1_body["work_order_id"])
    ok = scan(env, wo1_body["work_order_id"], old_pack)
    assert ok["outcome"] == "ACCEPT", ok
    assert ok["decoded"]["revision_code"]["revision_id"] == r1

    # A work order for production after B's effective date, issued BEFORE B is released.
    wo_future = work_order(env, "2026-12-05").json()
    assert wo_future["expected_revision_id"] == r1

    # Change B releases R2 for the same pack; R1 becomes superseded.
    b = simulate(env, DEMO_B, LATER)
    b_revs = commit_and_draft(env, b["change_id"])
    approve_and_release(env, *same_sku_levels(b_revs))
    r2 = b_revs[VID]

    wo2 = work_order(env, "2026-12-02").json()
    assert wo2["expected_revision_id"] == r2
    current = scan(env, wo2["work_order_id"], print_job(env, wo2["work_order_id"]))
    assert current["outcome"] == "ACCEPT", current

    # The old pack, scanned for the new work order: product barcode still matches, still held.
    held = scan(env, wo2["work_order_id"], old_pack)
    assert held["outcome"] == "HOLD"
    assert "SUPERSEDED_REVISION" in codes(held)
    assert not codes(held) & {"GTIN_MISMATCH", "LOT_MISMATCH", "NO_PRODUCT_CODE"}
    assert held["decoded"]["product"]["01"] == current["decoded"]["product"]["01"]

    # Effectivity: R1 is still the right artwork for production on 21 Nov (B takes effect 1 Dec).
    assert scan(env, wo1_body["work_order_id"], old_pack)["outcome"] == "ACCEPT"
    # The work order dated 5 Dec was issued before B's release: it is now stale.
    stale = scan(env, wo_future["work_order_id"], old_pack)
    assert stale["outcome"] == "HOLD" and "WORK_ORDER_REVISION_SUPERSEDED" in codes(stale)

    # Both outcomes are in the hash-chained audit trail.
    env.as_user("qa")
    events = env.c.get(f"/api/v1/work-orders/{wo2['work_order_id']}").json()["events"]
    kinds = [e["event_type"] for e in events]
    assert kinds[0] == "WORK_ORDER_CREATED" and "PACK_ACCEPTED" in kinds and "PACK_HELD" in kinds
    assert env.c.get("/api/v1/audit/verify-chain").json()["ok"] is True


def test_wrong_lot_missing_revision_code_and_png_scan(env: Env) -> None:
    _, a_revs = release_all_of_a(env)
    wo = work_order(env, "2026-11-21").json()
    pack = print_job(env, wo["work_order_id"])
    # A photo-like scan: the print job rendered to pixels.
    assert scan(env, wo["work_order_id"], pdf_to_png(pack), "png")["outcome"] == "ACCEPT"

    wrong_lot = work_order(env, "2026-11-21", lot="LOT-999").json()
    held = scan(env, wrong_lot["work_order_id"], pack)
    assert held["outcome"] == "HOLD" and "LOT_MISMATCH" in codes(held)

    # The bare released artwork has no revision code: held, never assumed current.
    with pymupdf.open(stream=pack, filetype="pdf") as doc:
        assert doc.page_count == 1
    env.as_user("engineer")
    bare = env.c.get(f"/api/v1/labels/{a_revs[VID]}/artwork").content
    held = scan(env, wo["work_order_id"], bare)
    assert held["outcome"] == "HOLD" and "NO_REVISION_CODE" in codes(held)


def test_roles_inputs_and_no_released_artwork(env: Env) -> None:
    # Only seeded revision C exists: no released artwork to print.
    r = work_order(env, "2026-11-21")
    assert r.status_code == 409 and r.json()["error"]["code"] == "NO_RELEASED_ARTWORK"
    release_all_of_a(env)
    env.as_user("operator")
    payload = {**VARIANT, "lot": "DEMO-LOT-001", "effective_date": "2026-11-21"}
    assert env.c.post("/api/v1/work-orders", json=payload).status_code == 403
    wo = work_order(env, "2026-11-21").json()["work_order_id"]
    env.as_user("engineer")
    body = {"file_b64": "AAAA", "kind": "pdf"}
    assert env.c.post(f"/api/v1/work-orders/{wo}/scan", json=body).status_code == 403
    env.as_user("operator")
    bad = env.c.post(
        f"/api/v1/work-orders/{wo}/scan", json={"file_b64": "not base64!", "kind": "pdf"}
    )
    assert bad.status_code == 422
    unknown = work_order(env, "2026-11-21", language="it")
    assert unknown.status_code in {404, 422}
    env.as_user("operator")
    assert env.c.post("/api/v1/work-orders/wo-nope/scan", json=body).status_code == 404


def test_carton_contents_scans_have_distinct_roles_and_lots(env: Env) -> None:
    release_all_of_a(env)
    shelf = work_order(env, "2026-11-21", pack_level="shelf").json()
    pouch = print_job(env, work_order(env, "2026-11-21").json()["work_order_id"])
    carton = print_job(env, shelf["work_order_id"])

    body = {"pouch": upload(pouch), "carton": upload(carton), "capture_source": "digital"}
    url = f"/api/v1/work-orders/{shelf['work_order_id']}/pair-scan"
    env.as_user("engineer")
    assert env.c.post(url, json=body).status_code == 403
    env.as_user("operator")
    assert env.c.post(url, json=body).json()["outcome"] == "ACCEPT"
    # Full identity requires an independently scanned token even when the barcode pair passes.
    full_url = url.replace("/pair-scan", "/identity-scan")
    missing = env.c.post(full_url, json=body).json()
    assert missing["outcome"] == "HOLD" and missing["reasons"] == ["MOCK_PRODUCT_RESCAN"]
    assert missing["decoded"]["pouch"]["gauge_fr"] == 7
    assert missing["expected"]["expiry_ai17"] == missing["decoded"]["pouch"]["product"]["17"]
    for sku, outcome in [(shelf["sku"], "ACCEPT"), ("CVC-7020-9F-20-1L", "HOLD")]:
        token = {"kind": "png", "file_b64": base64.b64encode(mock_token_png(sku)).decode()}
        checked = env.c.post(full_url, json={**body, "mock_product": token}).json()
        assert checked["outcome"] == outcome
        assert checked["decoded"]["mock_product"]["sku"] == sku
        assert checked["reasons"] == ([] if outcome == "ACCEPT" else ["MOCK_PRODUCT_SKU_MISMATCH"])
    swapped = env.c.post(url, json={**body, "carton": upload(pouch), "pouch": upload(carton)})
    assert set(swapped.json()["reasons"]) == {
        "CARTON_GTIN_MISMATCH",
        "POUCH_GTIN_MISMATCH",
        "CARTON_REVISION_NOT_CURRENT",
        "POUCH_REVISION_NOT_CURRENT",
    }
    other = work_order(env, "2026-11-21", pack_level="shelf", lot="OTHER").json()
    env.as_user("operator")
    wrong = env.c.post(f"/api/v1/work-orders/{other['work_order_id']}/pair-scan", json=body)
    assert set(wrong.json()["reasons"]) == {"CARTON_LOT_MISMATCH", "POUCH_LOT_MISMATCH"}
    event = env.c.get(f"/api/v1/work-orders/{other['work_order_id']}").json()["events"][-1]
    assert event["payload"] == wrong.json()


def test_pair_check_holds_a_pack_level_that_is_not_in_effect(env: Env) -> None:
    """ADR-037 (b), the E8 rehearsal finding: a carton must not pass beside a pouch printed from
    content that is not in effect (no revision code, or a superseded revision), and vice versa."""
    _, a_revs = release_all_of_a(env)
    shelf_a = work_order(env, "2026-11-21", pack_level="shelf").json()["work_order_id"]
    carton_a = print_job(env, shelf_a)
    pouch_a = print_job(env, work_order(env, "2026-11-21").json()["work_order_id"])
    assert pair(env, shelf_a, pouch_a, carton_a)["outcome"] == "ACCEPT"

    # Released artwork without the print-job revision strip: GTIN, lot and expiry all match, but
    # nothing proves which revision it is, so it is held (the E8 control was such a pouch).
    env.as_user("engineer")
    bare = env.c.get(f"/api/v1/labels/{a_revs[VID]}/artwork").content
    held = pair(env, shelf_a, bare, carton_a)
    assert held["outcome"] == "HOLD" and held["reasons"] == ["POUCH_REVISION_CODE_MISSING"]

    # Change B releases new pouch and carton artwork together for production from 1 Dec.
    b_revs = commit_and_draft(env, simulate(env, DEMO_B, LATER)["change_id"])
    approve_and_release(env, *same_sku_levels(b_revs))
    shelf_b = work_order(env, "2026-12-02", pack_level="shelf").json()["work_order_id"]
    carton_b = print_job(env, shelf_b)
    pouch_b = print_job(env, work_order(env, "2026-12-02").json()["work_order_id"])
    assert pair(env, shelf_b, pouch_b, carton_b)["outcome"] == "ACCEPT"
    old_pouch = pair(env, shelf_b, pouch_a, carton_b)
    assert old_pouch["reasons"] == ["POUCH_REVISION_SUPERSEDED"], old_pouch
    assert old_pouch["decoded"]["pouch"]["expected_revision_id"] == b_revs[VID]
    old_carton = pair(env, shelf_b, pouch_b, carton_a)
    assert old_carton["reasons"] == ["CARTON_REVISION_SUPERSEDED"], old_carton
    # Effectivity: on 21 Nov the A pair is still the right pair.
    assert pair(env, shelf_a, pouch_a, carton_a)["outcome"] == "ACCEPT"


def _blank_label_text(job: bytes, words: str) -> bytes:
    """A counterfeit: the genuine revision strip kept, part of the label artwork removed."""
    doc = pymupdf.open(stream=job, filetype="pdf")
    page = doc[0]
    hits = page.search_for(words)
    assert hits, words
    for r in hits:
        page.draw_rect(
            pymupdf.Rect(r.x0, r.y0, r.x1 + 160, r.y1 + 24), color=(1, 1, 1), fill=(1, 1, 1)
        )
    out: bytes = doc.tobytes()
    return out


def test_reused_revision_code_on_other_artwork_is_held(env: Env) -> None:
    """Phase 3: a correct revision code no longer suffices; the visible label artwork of a flat
    print-job capture must match the approved artwork the code points to."""
    release_all_of_a(env)
    wo = work_order(env, "2026-11-21").json()["work_order_id"]
    job = print_job(env, wo)
    genuine = scan(env, wo, job)
    assert genuine["outcome"] == "ACCEPT" and genuine["artwork"]["status"] == "MATCH", genuine
    assert scan(env, wo, pdf_to_png(job, 200), "png")["artwork"]["status"] == "MATCH"

    fake = scan(env, wo, _blank_label_text(job, "Zenith Demo Medical"), "pdf")
    assert fake["decoded"]["revision_code"] is not None  # the code itself is genuine
    assert fake["outcome"] == "HOLD" and "ARTWORK_MISMATCH" in codes(fake), fake
    assert fake["artwork"]["status"] == "MISMATCH"


def test_a_photo_like_capture_is_not_judged_on_artwork(env: Env) -> None:
    """A capture whose shape is not the print job's is UNCONFIRMED: no artwork verdict either way,
    so it is never ACCEPT: with the revision code correct it is REVIEW_REQUIRED (v6 review)."""
    release_all_of_a(env)
    wo = work_order(env, "2026-11-21").json()["work_order_id"]
    job = print_job(env, wo)
    import io

    from PIL import Image

    img = Image.open(io.BytesIO(pdf_to_png(job, 200)))
    padded = Image.new("RGB", (img.width + 200, img.height), "white")
    padded.paste(img, (100, 0))
    buf = io.BytesIO()
    padded.save(buf, "PNG")
    result = scan(env, wo, buf.getvalue(), "png")
    assert result["artwork"]["status"] == "UNCONFIRMED"
    assert "ARTWORK_MISMATCH" not in codes(result)
    # Not judged on artwork is not a pass: the identity checks passed, so review is required.
    assert result["outcome"] == "REVIEW_REQUIRED" and codes(result) == {"ARTWORK_UNCONFIRMED"}
