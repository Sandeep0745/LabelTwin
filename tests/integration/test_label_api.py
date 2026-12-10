"""Label API: draft for a change, artwork, redline, verify, findings, and storage integrity."""

import io
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from labeltwin.authoring.redline import COLORS
from labeltwin.domain.hashing import bytes_hash
from labeltwin.rules.loader import Dataset, load_dataset
from labeltwin_api.deps import get_dataset, get_store
from labeltwin_api.main import create_app
from labeltwin_api.seed import seed_demo
from labeltwin_api.storage import LocalArtifactStore
from tests.conftest import CSRF, add_demo_users, idem, login

DEMO_A = {"type": "facts", "skus": "all", "set": {"mri_safety": "MR Conditional"}}


@pytest.fixture(scope="module")
def ds() -> Dataset:
    return load_dataset()


@pytest.fixture
def client(
    migrated_engine: Engine, ds: Dataset, tmp_path: Path
) -> Iterator[tuple[TestClient, Path]]:
    from labeltwin_api.db.session import get_session

    factory = sessionmaker(bind=migrated_engine, expire_on_commit=False)
    with factory() as s:
        seed_demo(s, ds, reset=False)
        add_demo_users(s)

    def _session() -> Iterator[Session]:
        with factory() as sess:
            yield sess

    store_root = tmp_path / "store"
    app = create_app()
    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_dataset] = lambda: ds
    app.dependency_overrides[get_store] = lambda: LocalArtifactStore(store_root)
    with TestClient(app, headers=CSRF) as c:
        login(c, "engineer")
        yield c, store_root


def _demo_drafts(c: TestClient) -> list[dict[str, object]]:
    sim = c.post(
        "/api/v1/changes/simulate", json={"change": DEMO_A, "effective_at": "2026-11-25T00:00:00Z"}
    )
    change_id = sim.json()["change_id"]
    assert c.post(f"/api/v1/changes/{change_id}/commit", headers=idem()).status_code == 200
    r = c.post(f"/api/v1/changes/{change_id}/draft-labels")
    assert r.status_code == 201
    revisions: list[dict[str, object]] = r.json()["revisions"]
    return revisions


def test_draft_verify_and_redline_for_demo_a(client: tuple[TestClient, Path]) -> None:
    c, _ = client
    revs = _demo_drafts(c)
    assert len(revs) == 8 and {r["status"] for r in revs} == {"AUTHORING"}
    rid = next(r["revision_id"] for r in revs if str(r["variant_id"]).endswith(":unit:US-en"))
    art = c.get(f"/api/v1/labels/{rid}/artwork")
    assert art.headers["content-type"] == "application/pdf"
    assert bytes_hash(art.content) == art.headers["x-artifact-hash"]
    v = c.post(f"/api/v1/labels/{rid}/verify").json()
    blocking = {
        (f["check_id"], f["element_key"]) for f in v["findings"] if f["severity"] == "blocking"
    }
    # Phrases are approved (provisionally, ADR-015) and the artwork passes every content check.
    assert blocking == set()
    assert v["status"] == "PENDING_RA"
    assert v["decoded"]["elements"]["10"] == "DEMO-LOT-001"
    red = c.get(f"/api/v1/labels/{rid}/redline").json()
    assert red["added"] == ["MR_CONDITIONAL_SYMBOL", "MR_CONDITIONS_STATEMENT"]
    assert red["removed"] == ["MARKETING_TAGLINE", "MR_UNSAFE_SYMBOL"]
    assert c.get(f"/api/v1/labels/{rid}/redline.png").headers["content-type"] == "image/png"
    # 10 Dec: the proposed US-METHOD-OF-USE (801.109(b)(2)) is a known legal gap on US labels
    assert c.get(f"/api/v1/labels/{rid}/findings").json()["verdict"] == "REVIEW_REQUIRED"
    assert c.get(f"/api/v1/labels/{rid}").json()["status"] == "PENDING_RA"


def test_redline_shows_a_new_barcode_date(client: tuple[TestClient, Path]) -> None:
    """A new shelf life changes no required element, only the printed date: the redline says so."""
    c, _ = client
    change = {"type": "facts", "skus": ["CVC-7020-15-1L"], "set": {"shelf_life_months": 36}}
    sim = c.post(
        "/api/v1/changes/simulate", json={"change": change, "effective_at": "2026-11-25T00:00:00Z"}
    ).json()
    cid = sim["change_id"]
    assert c.post(f"/api/v1/changes/{cid}/commit", headers=idem()).status_code == 200
    rid = c.post(f"/api/v1/changes/{cid}/draft-labels").json()["revisions"][0]["revision_id"]
    red = c.get(f"/api/v1/labels/{rid}/redline").json()
    assert red["added"] == red["changed"] == []
    assert red["printed"] == {"UDI_DI": {"Barcode use by (17)": ["281130", "291130"]}}
    png = Image.open(io.BytesIO(c.get(f"/api/v1/labels/{rid}/redline.png").content)).convert("RGB")
    below_legend = png.crop((0, 80, png.width, png.height))
    colors = {color for _, color in below_legend.getcolors(1 << 24) or []}
    assert COLORS["changed"] in colors


def test_tampered_stored_file_is_never_served_or_verified(client: tuple[TestClient, Path]) -> None:
    """SWAP_FILE at the storage level: a replaced file fails its content-hash integrity check."""
    c, store_root = client
    rid = _demo_drafts(c)[0]["revision_id"]
    pdf_hash = c.get(f"/api/v1/labels/{rid}").json()["artifact_hash"].removeprefix("sha256:")
    path = store_root / pdf_hash[:2] / f"{pdf_hash}.pdf"
    path.write_bytes(path.read_bytes() + b"%tampered")
    assert c.get(f"/api/v1/labels/{rid}/artwork").status_code == 404
    r = c.post(f"/api/v1/labels/{rid}/verify")
    assert r.status_code == 404 and r.json()["error"]["code"] == "ARTIFACT_NOT_FOUND"


def test_single_variant_draft_without_change(client: tuple[TestClient, Path]) -> None:
    c, _ = client
    r = c.post("/api/v1/labels/draft", json={"variant_id": "CVC-7020-20-1L:shelf:EU-fr"})
    assert r.status_code == 201 and r.json()["status"] == "AUTHORING"
    detail = c.get(f"/api/v1/labels/{r.json()['revision_id']}").json()
    assert "LOT_NUMBER" in {e["key"] for e in detail["elements"]}  # the pre-existing gap is closed


def test_label_errors_are_typed(client: tuple[TestClient, Path]) -> None:
    c, _ = client
    assert c.post("/api/v1/labels/draft", json={"variant_id": "NOPE"}).status_code == 404
    assert c.post("/api/v1/changes/chg-missing/draft-labels").status_code == 404
    assert c.get("/api/v1/labels/rev-missing").status_code == 404


def test_store_rejects_path_tricks(tmp_path: Path) -> None:
    store = LocalArtifactStore(tmp_path)
    with pytest.raises(ValueError):
        store.get("sha256:../../etc/passwd", "pdf")
    with pytest.raises(ValueError):
        store.put(b"x", "../pdf")
