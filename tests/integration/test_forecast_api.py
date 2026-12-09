"""FR-80 (ADR-050): the change forecast through the API. Signed-in users only, nothing is recorded,
and its numbers are those the real impact check gives for the same change."""

import pytest
from sqlalchemy import func, select

from labeltwin.rules.loader import load_dataset
from labeltwin_api.db import models as m
from labeltwin_api.seed import add_ruler
from tests.integration.conftest import Env

BASE = "/api/v1/forecast"


def recorded(e: Env) -> tuple[int, int]:
    with e.db() as s:
        return (
            int(s.scalar(select(func.count()).select_from(m.AuditEvent)) or 0),
            int(s.scalar(select(func.count()).select_from(m.ChangeRequest)) or 0),
        )


def test_sign_in_and_a_known_product_are_required(env: Env) -> None:
    assert env.c.get(BASE).status_code == 401
    env.as_user("auditor")
    assert env.c.get(BASE, params={"product": "NO-SUCH"}).status_code == 404


def test_the_forecast_is_read_only_and_covers_every_label(env: Env) -> None:
    env.as_user("auditor")
    before = recorded(env)
    body = env.c.get(BASE).json()
    ids = {x["variant_id"] for x in body["labels"]}
    assert len(ids) == 32 and body["product"] == "CVC-7020"
    for r in body["rows"]:
        assert r["fails"] + r["review"] + r["same"] == len(ids)
        assert set(r["cells"]) <= ids and len(r["cells"]) == r["fails"] + r["review"]
    assert {r["kind"] for r in body["rows"]} == {"NEW_RULE", "RULE_TEXT", "PRODUCT"}
    assert "not how likely" in body["notice"] and "No machine learning" in body["notice"]
    assert recorded(env) == before


@pytest.mark.parametrize(
    "row_id", ["new-rule:EU", "new-rule:US-DATE-FORMAT", "product:sterilization_method=RADIATION"]
)
def test_the_real_impact_check_finds_the_same_labels(env: Env, row_id: str) -> None:
    env.as_user("engineer")
    row = next(r for r in env.c.get(BASE).json()["rows"] if r["id"] == row_id)
    r = env.c.post(
        "/api/v1/changes/simulate", json={"product_id": "CVC-7020", "change": row["change"]}
    )
    assert r.status_code == 201, r.text
    impact = r.json()
    assert {v["variant_id"] for v in impact["affected"]} == set(row["cells"])
    assert impact["missing_wording"] == row["missing_wording"]


def test_the_second_product_has_its_own_forecast(env: Env) -> None:
    with env.db() as s:
        add_ruler(s, load_dataset())
        s.commit()
    env.as_user("engineer")
    body = env.c.get(BASE, params={"product": "WR-83"}).json()
    assert body["product"] == "WR-83" and len(body["labels"]) == 16
    assert all(x["sku"].startswith("WR-83") for x in body["labels"])
