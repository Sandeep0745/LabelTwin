import pymupdf
from sqlalchemy import select

from labeltwin.domain.hashing import bytes_hash
from labeltwin.verification.barcode import decode_gs1_datamatrix
from labeltwin_api.db import models as m
from tests.integration.test_governance_api import release, sign

PATH = "/api/v1/changes/sku-proposals"
DEFAULT = {"french_size": 9, "length_cm": 20, "lumen_count": 1}


def test_comparison_uses_printed_identity_and_preserves_release(env):
    vid = "CVC-7020-20-1L:unit:US-en"
    env.as_user("engineer")
    rid = env.c.post("/api/v1/labels/draft", json={"variant_id": vid}).json()["revision_id"]
    artifact = env.c.post(f"/api/v1/labels/{rid}/verify").json()["artifact_hash"]
    sign(env, "ra", rid, artifact)
    sign(env, "qa", rid, artifact)
    assert release(env, rid).json()["status"] == "RELEASED"
    env.as_user("engineer")
    r = env.c.post(PATH, json=DEFAULT)
    assert r.status_code == 201, r.text
    report = r.json()
    url = f"{PATH}/{report['proposal_id']}"
    assert env.c.get(url).json() == report
    siblings = report["siblings"]
    assert len(siblings) == 4
    first = siblings[0]
    assert first["matching_fields"] == ["length", "lumen count"]
    assert first["proof"]["sku"] == "CVC-7020-20-1L"
    assert first["proof"]["pdf_hash"] == artifact
    assert first["proof"]["revision_id"] == rid
    assert siblings[-1]["matching_fields"] == []
    candidate = report["candidate"]
    for p, gauge in [(candidate, 9), (first["proof"], 7)]:
        pdf = env.c.get(f"{url}/proofs/{p['sku']}/pdf").content
        assert bytes_hash(pdf) == p["pdf_hash"]
        with pymupdf.open(stream=pdf, filetype="pdf") as doc:
            assert f"{gauge} Fr" in doc[0].get_text()
        assert env.c.get(f"{url}/proofs/{p['sku']}/png").content.startswith(b"\x89PNG")
    packs = report["proposed_sku"]["pack_levels"]
    assert len({p["gtin"] for p in packs}) == 2
    printed = env.c.get(f"{url}/proofs/{candidate['sku']}/png").content
    decoded = decode_gs1_datamatrix(printed)
    assert decoded.elements["01"] == next(p["gtin"] for p in packs if p["level"] == "unit")
    changed = env.c.post(PATH, json={**DEFAULT, "length_cm": 15, "french_size": 8}).json()
    assert changed["siblings"][0]["proof"]["sku"] == "CVC-7020-15-1L"
    assert changed["candidate"]["french_size"] == 8
    assert env.c.get(url).json() == report
    assert bytes_hash(env.c.get(f"/api/v1/labels/{rid}/artwork").content) == artifact
    with env.db() as session:
        assert session.get(m.Sku, candidate["sku"]) is None
        assert session.get(m.LabelRevision, rid).status == "RELEASED"
        used = set(session.scalars(select(m.PackLevelConfig.approved_gtin)))
        assert not used.intersection(p["gtin"] for p in packs)
    assert env.c.get("/api/v1/audit/verify-chain").json()["ok"]


def test_invalid_proposal_and_permissions(env):
    env.as_user("operator")
    assert env.c.post(PATH, json=DEFAULT).status_code == 403
    env.as_user("engineer")
    assert env.c.post(PATH, json={**DEFAULT, "length_cm": 0}).status_code == 422
