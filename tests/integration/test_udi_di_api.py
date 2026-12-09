"""MDR Annex VI Part C 3.9: the change simulation also reports the packs that need a new UDI-DI."""

from tests.integration.conftest import Env
from tests.integration.test_governance_api import DEMO_A


def simulate(env: Env, change: dict) -> dict:  # type: ignore[type-arg]
    env.as_user("engineer")
    r = env.c.post(
        "/api/v1/changes/simulate", json={"change": change, "effective_at": "2026-11-25T00:00:00Z"}
    )
    assert r.status_code == 201, r.text
    body: dict = r.json()  # type: ignore[type-arg]
    return body


def test_a_sterile_status_change_reports_every_pack_as_needing_a_new_udi_di(env: Env) -> None:
    body = simulate(env, {"type": "facts", "skus": "all", "set": {"sterile": False}})
    found = body["udi_di_impact"]
    assert len(found) == 8  # 4 SKUs x unit and shelf
    assert {f["status"] for f in found} == {"NEW_UDI_DI_REQUIRED"}
    assert all(f["elements"] == ["(d) packaged sterile"] for f in found)
    assert all(f["gtin_before"] == f["gtin_after"] for f in found)  # no GTIN is ever invented


def test_a_change_that_is_not_a_3_9_element_reports_none(env: Env) -> None:
    assert simulate(env, DEMO_A)["udi_di_impact"] == []  # MR safety is not a listed element


def test_one_sku_flags_only_its_own_packs(env: Env) -> None:
    body = simulate(
        env, {"type": "facts", "skus": ["CVC-7020-15-1L"], "set": {"single_use": False}}
    )
    assert {(f["sku"], f["pack_level"]) for f in body["udi_di_impact"]} == {
        ("CVC-7020-15-1L", "unit"),
        ("CVC-7020-15-1L", "shelf"),
    }
