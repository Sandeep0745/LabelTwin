"""Phase 2 exit tests: Demo A and the dev event vs the FROZEN answer key, read-only simulation,
determinism, API contract, persistence and the where-used baseline (FR-23…FR-25).

Only the demo and dev events are used here. Held-out events are scored in Phases 5 and 7.
"""

from collections.abc import Iterator
from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select, text
from sqlalchemy.orm import Session, sessionmaker

from labeltwin.compiler.changes import parse_change
from labeltwin.compiler.simulate import baseline_label_states, simulate_change
from labeltwin.domain.hashing import content_hash
from labeltwin.evaluation.baselines import where_used
from labeltwin.evaluation.oracle import compare, load_oracle
from labeltwin.rules.loader import DATA_DIR, Dataset, load_dataset
from labeltwin_api.db import models as m
from labeltwin_api.deps import get_dataset
from labeltwin_api.main import create_app
from labeltwin_api.seed import seed_demo
from tests.conftest import CSRF, add_demo_users, login

ORACLE = DATA_DIR / "oracle_manifests" / "change_events_v1.yaml"
ON = date(2026, 11, 25)
DEMO_A = {"type": "facts", "skus": "all", "set": {"mri_safety": "MR Conditional"}}


@pytest.fixture(scope="module")
def ds() -> Dataset:
    return load_dataset()


@pytest.mark.parametrize("event_id", ["CE-01", "CE-02"])
def test_matches_frozen_answer_key(ds: Dataset, event_id: str) -> None:
    """Demo A (CE-01) and the dev event (CE-02) agree with the pre-registered oracle exactly."""
    (event,) = [e for e in load_oracle(ds, ORACLE, {"demo", "dev"}) if e.id == event_id]
    report = simulate_change(ds, parse_change(event.change), ON)
    assert compare(report, event) == []


def test_demo_a_shape(ds: Dataset) -> None:
    """Roadmap Phase 2: US variants gain 2 / lose 1; EU unaffected; EU shelf gap is pre-existing."""
    report = simulate_change(ds, parse_change(DEMO_A), ON)
    assert {v.context.market for v in report.impacted} == {"US"} and len(report.impacted) == 8
    for v in report.impacted:
        assert v.created == ("MR_CONDITIONAL_SYMBOL", "MR_CONDITIONS_STATEMENT")
        assert v.retired == ("MR_UNSAFE_SYMBOL",)
    eu_shelf = next(
        v for v in report.variants if v.context.variant_id == "CVC-7020-20-3L:shelf:EU-fr"
    )
    assert not eu_shelf.impacted and eu_shelf.pre_existing == (("UNMET", "LOT_NUMBER"),)


def test_simulation_is_deterministic(ds: Dataset) -> None:
    """I-8: three runs, one impact hash."""
    change = parse_change(DEMO_A)
    assert len({simulate_change(ds, change, ON).impact_hash for _ in range(3)}) == 1


def test_simulation_does_not_mutate_the_dataset(ds: Dataset) -> None:
    before = content_hash(ds.family.model_dump(mode="json"))
    simulate_change(
        ds, parse_change({"type": "facts", "skus": "all", "set": {"rx_device": False}}), ON
    )
    assert content_hash(ds.family.model_dump(mode="json")) == before


def test_where_used_cannot_name_new_elements(ds: Dataset) -> None:
    """The primary comparison in one line: B2 finds the affected labels via existing links, but
    can only point at existing elements, never at the newly required ones."""
    labels = baseline_label_states(ds)
    b2 = where_used(labels, parse_change(DEMO_A))
    report = simulate_change(ds, parse_change(DEMO_A), ON, labels)
    assert set(b2.flagged) == {v.context.variant_id for v in report.impacted}
    created = {k for v in report.impacted for k in v.created}
    flagged = {k for keys in b2.flagged.values() for k in keys}
    assert created and not (created & flagged)


# ---- API + persistence ----


@pytest.fixture
def api(migrated_engine: Engine, ds: Dataset) -> Iterator[tuple[TestClient, Session]]:
    from labeltwin_api.config import Settings, get_settings
    from labeltwin_api.db.session import get_session

    factory = sessionmaker(bind=migrated_engine, expire_on_commit=False)
    with factory() as s:
        seed_demo(s, ds, reset=False)
        add_demo_users(s)

    def _session() -> Iterator[Session]:
        with factory() as sess:
            yield sess

    app = create_app()
    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_dataset] = lambda: ds
    app.dependency_overrides[get_settings] = lambda: Settings()
    with TestClient(app, headers=CSRF) as client, factory() as check:
        login(client, "engineer")
        yield client, check


def _approved_state(s: Session) -> str:
    rows: list[Any] = []
    for model, col in (
        (m.ProductSnapshot, m.ProductSnapshot.snapshot_hash),
        (m.RuleVersion, m.RuleVersion.content_hash),
        (m.LabelRevision, m.LabelRevision.content_hash),
        (m.ProductFact, m.ProductFact.id),
        (m.LabelElementRow, m.LabelElementRow.id),
    ):
        rows.append(sorted(s.scalars(select(col))))
        rows.append(s.scalar(select(func.count()).select_from(model)))
    return content_hash(rows)


def test_api_simulate_and_fetch(api: tuple[TestClient, Session]) -> None:
    client, s = api
    before = _approved_state(s)
    r = client.post(
        "/api/v1/changes/simulate", json={"change": DEMO_A, "effective_at": "2026-11-25T00:00:00Z"}
    )
    assert r.status_code == 201
    body = r.json()
    assert len(body["affected"]) == 8 and len(body["unaffected_variant_ids"]) == 24
    assert body["simulation_only"] is True and body["requires_human_review"] is True
    assert body["where_used_baseline"]["new_elements_not_findable"]
    got = client.get(f"/api/v1/changes/{body['change_id']}/impact").json()
    assert got["impact_hash"] == body["impact_hash"] and got["status"] == "SIMULATED"
    # FR-25: approved state untouched; only the request and its computed impact were recorded.
    s.expire_all()
    assert _approved_state(s) == before
    assert s.scalar(select(func.count()).select_from(m.ObligationRun)) == 32
    items = s.scalars(select(m.ImpactItem.delta_type)).all()
    assert items.count("CREATED") == 16 and items.count("RETIRED") == 8


def test_api_rejects_invalid_change(api: tuple[TestClient, Session]) -> None:
    client, _ = api
    bad_gtin = {
        "type": "pack_gtin",
        "sku": "CVC-7020-15-1L",
        "pack_level": "unit",
        "gtin": "00614141702054",
    }
    r = client.post("/api/v1/changes/simulate", json={"change": bad_gtin})
    assert r.status_code == 422 and r.json()["error"]["code"] == "CHANGE_INVALID"
    observed = {"type": "facts", "skus": "all", "set": {"length_cm": 30}}
    r = client.post("/api/v1/changes/simulate", json={"change": observed})
    assert r.status_code == 422 and "observations" in r.json()["error"]["message"]
    assert (
        client.post("/api/v1/changes/simulate", json={"change": {"type": "magic"}}).status_code
        == 422
    )


def test_printed_expiry_reason_is_saved_for_only_the_changed_sku(
    api: tuple[TestClient, Session],
) -> None:
    client, session = api
    sku = "CVC-7020-15-1L"
    change = {"type": "facts", "skus": [sku], "set": {"shelf_life_months": 36}}
    response = client.post(
        "/api/v1/changes/simulate", json={"change": change, "effective_at": "2026-11-25T00:00:00Z"}
    )
    assert response.status_code == 201, response.text
    body = response.json()
    fields = {"Barcode use by (17)": ["281130", "291130"]}
    assert len(body["affected"]) == 8 and len(body["unaffected_variant_ids"]) == 24
    for variant in body["affected"]:
        assert variant["sku"] == sku
        assert variant["printed_changes"] == {"UDI_DI": fields}
        assert variant["value_changed"] == []
    items = session.scalars(
        select(m.ImpactItem).where(m.ImpactItem.change_request_id == body["change_id"])
    ).all()
    assert len(items) == 8
    assert all(item.proof_refs_json["printed_changes"] == fields for item in items)


def test_api_unknown_product_and_change(api: tuple[TestClient, Session]) -> None:
    client, _ = api
    r = client.post("/api/v1/changes/simulate", json={"product_id": "NOPE", "change": DEMO_A})
    assert r.status_code == 404
    assert client.get("/api/v1/changes/chg-missing/impact").status_code == 404


def test_api_refuses_when_database_drifted_from_files(api: tuple[TestClient, Session]) -> None:
    """Never simulate against stale data: a changed rule hash in the DB -> 409."""
    client, s = api
    s.execute(
        text(
            "UPDATE rule_versions SET content_hash = 'sha256:tampered' WHERE id = 'US-RX-ONLY@1.0'"
        )
    )
    s.commit()
    r = client.post("/api/v1/changes/simulate", json={"change": DEMO_A})
    assert r.status_code == 409 and r.json()["error"]["code"] == "DATASET_OUT_OF_SYNC"
