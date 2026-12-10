"""Phase 1 exit tests: seed (counts, refusal, determinism), read API, and the G0 trace."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session, sessionmaker

from labeltwin.rules.loader import load_dataset
from labeltwin.rules.trace import trace_element
from labeltwin_api.db import models as m
from labeltwin_api.seed import SeedRefused, seed_demo

EXPECTED_COUNTS = {
    "source_documents": 10,  # + ECFR-21-801-18, EU-IMPL-2025-1234, EU-MDR-ANNEX-VI-C (10 Dec)
    "market_configs": 4,
    "products": 1,
    "skus": 4,
    "pack_levels": 8,
    "product_snapshots": 4,
    "product_facts": 96,  # + 3 operator facts x 4 SKUs (7 Dec), + 3 more x 4 SKUs (10 Dec)
    "fact_observations": 16,
    "symbol_refs": 12,  # + STERILE_R, STERILE_STEAM (8 Dec)
    "phrases": 24,  # one row per text; + CUSTOM_MADE_DEVICE (9 Dec), + 10 texts (10 Dec)
    "rule_versions": 10,
    "rule_fixtures": 27,
    "label_templates": 2,
    "label_variants": 32,
    "label_revisions": 32,
    "label_elements": 200,
    # Phase 2-4 tables: emptied by a reset (the audit ledger is append-only and not listed)
    "change_requests": 0,
    "obligation_runs": 0,
    "obligations": 0,
    "obligation_justifications": 0,
    "impact_items": 0,
    "eco_records": 0,
    "validation_runs": 0,
    "validation_findings": 0,
    "approvals": 0,
    "artifact_manifests": 0,
    "ai_candidates": 0,
    "phrase_drafts": 0,  # FR-64: adopted wording starts empty
    "back_translations": 0,  # FR-65
    "label_prompts": 0,  # FR-66
    "change_prompts": 0,  # FR-69
    "layout_suggestions": 0,  # FR-67
    "agent_runs": 0,  # FR-76
    "source_alerts": 0,  # FR-77
    "watch_runs": 0,  # FR-77
    "idempotency_keys": 0,
}


@pytest.fixture
def session(migrated_engine: Engine) -> Iterator[Session]:
    with sessionmaker(bind=migrated_engine)() as s:
        yield s


@pytest.fixture
def seeded(session: Session) -> Session:
    seed_demo(session, load_dataset(), reset=False)
    return session


def test_seed_counts(session: Session) -> None:
    report = seed_demo(session, load_dataset(), reset=False)
    assert report.counts == EXPECTED_COUNTS
    assert set(report.rule_status.values()) == {"ACTIVE_FOR_DEMO"}


def test_seed_refuses_to_overwrite_without_reset(seeded: Session) -> None:
    with pytest.raises(SeedRefused):
        seed_demo(seeded, load_dataset(), reset=False)


def test_reseed_gives_identical_hashes(seeded: Session) -> None:
    """I-8: same inputs, same content hashes."""

    def hashes() -> list[str]:
        return sorted(
            [
                *seeded.scalars(select(m.ProductSnapshot.snapshot_hash)),
                *seeded.scalars(select(m.RuleVersion.content_hash)),
                *seeded.scalars(select(m.LabelRevision.content_hash)),
            ]
        )

    first = hashes()
    seed_demo(seeded, load_dataset(), reset=True)
    assert hashes() == first


def test_baseline_never_comes_from_rules(seeded: Session) -> None:
    """ADR-012: baseline revisions are BASELINE rows; the EU shelf gap is really there."""
    revs = seeded.scalars(select(m.LabelRevision)).all()
    assert {r.source.value for r in revs} == {"BASELINE"}
    eu_shelf = seeded.get(m.LabelRevision, "CVC-7020-15-1L:shelf:EU-de@C")
    assert eu_shelf is not None
    assert "LOT_NUMBER" not in {e.stable_key for e in eu_shelf.elements}


def test_api_products(client: TestClient, seeded: Session) -> None:
    assert client.get("/api/v1/products").json() == [
        {
            "id": "CVC-7020",
            "family": "CVC-7020 central venous catheter (fictional)",
            "synthetic": True,
            "sku_count": 4,
        }
    ]
    detail = client.get("/api/v1/products/CVC-7020").json()
    assert detail["markets"] == ["EU-de", "EU-en", "EU-fr", "US-en"]
    assert detail["variant_count"] == 32
    assert detail["skus"][0]["pack_levels"][0] == {
        "level": "unit",
        "units_per_pack": 1,
        "approved_gtin": "00614141702015",
    }


def test_api_snapshots_show_provenance_and_observations(
    client: TestClient, seeded: Session
) -> None:
    """FR-02: every fact carries provenance; observed facts show their sources."""
    snaps = client.get("/api/v1/products/CVC-7020/snapshots").json()
    assert len(snaps) == 4
    facts = {f["key"]: f for f in snaps[0]["facts"]}
    assert all(f["provenance"] == "SYNTHETIC_TEST_FIXTURE" for f in facts.values())
    assert facts["mri_safety"]["value"] == "MR Unsafe"
    assert facts["length_cm"]["resolution"] == "RESOLVED"
    assert [o["source_system"] for o in facts["length_cm"]["observations"]] == ["ERP", "PLM"]


def test_api_typed_404(client: TestClient, seeded: Session) -> None:
    resp = client.get("/api/v1/products/NOPE")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "NOT_FOUND"


def test_api_rules_filters(client: TestClient, seeded: Session) -> None:
    us = client.get("/api/v1/rules", params={"jurisdiction": "US"}).json()
    assert len(us) == 5 and all(r["jurisdiction"] == "US" for r in us)
    assert all(r["citation_verified"] is True for r in us)
    # ADR-015: every approval says what kind it is; an AI approval is always flagged provisional
    # and a human one never names Claude (H-1 signed off by the project author, 23 Nov).
    for r in us:
        assert r["approved_by"] and r["review_kind"] in {"human", "ai_provisional"}
        assert r["provisional"] == (r["review_kind"] == "ai_provisional")
        if r["review_kind"] == "human":
            assert "claude" not in r["approved_by"].lower()
    assert all(r["evidence_ref"].startswith("data/sources/") for r in us)
    udi = next(r for r in us if r["rule_key"] == "US-UDI-LABEL")
    assert udi["exemptions"][0]["id"] == "UDI-EXCEPTION-801-30"
    assert len(client.get("/api/v1/rules", params={"status": "ACTIVE_FOR_DEMO"}).json()) == 10
    assert client.get("/api/v1/rules", params={"status": "BOGUS"}).status_code == 422


def test_api_sources(client: TestClient, seeded: Session) -> None:
    src = {s["id"]: s for s in client.get("/api/v1/sources").json()}
    assert src["OPENFDA-UDI-CVC-SAMPLE"]["provenance"] == "PUBLIC_VERIFIED_SOURCE"
    assert src["OPENFDA-UDI-CVC-SAMPLE"]["retrieved_at"] is not None
    assert src["ECFR-21-801"]["content_hash"].startswith("sha256:")
    assert src["ECFR-21-801"]["provenance"] == "PUBLIC_VERIFIED_SOURCE"


def test_gate_g0_udi_traces_fact_to_rule_to_output() -> None:
    """Gate G0: one label element traceable fact -> rule -> required output."""
    t = trace_element(
        load_dataset(),
        sku="CVC-7020-20-3L",
        revision="C",
        market="US",
        pack_level="shelf",
        language="en",
        element_key="UDI_DI",
    )
    (link,) = t.links
    assert link.rule.id == "US-UDI-LABEL"
    assert link.obligation.required_value == "10614141702043"
    assert {f.key for f in link.facts} == {"approved_gtin", "udi_exception_claimed"}
    assert link.obligation.justification.rule_content_hash == link.rule.content_hash
    assert link.obligation.justification.citation_verified is True
    # Citation verified by AI; sign-off recorded with its kind (human since H-1, 23 Nov).
    assert link.rule.provisional == (link.rule.review.reviewer_kind == "ai_provisional")
