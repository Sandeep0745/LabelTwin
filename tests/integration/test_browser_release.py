"""Real browser workflow with an isolated seeded database. Build apps/web first."""

import json
import os
import shutil
import socket
import subprocess
import threading
import zipfile
from pathlib import Path

import pytest
import uvicorn
from scripts.selection_study import collection_kit
from starlette.staticfiles import StaticFiles

from labeltwin.domain.hashing import bytes_hash
from labeltwin.evidence.pack import verify_pack
from labeltwin.manufacturing.identity import mock_token_png
from labeltwin.manufacturing.linecheck import RevisionCode, build_print_job
from labeltwin_api.config import REPO_ROOT
from labeltwin_api.seed import add_ruler
from tests.integration.test_governance_api import release, sign


@pytest.mark.skipif(not os.getenv("LABELTWIN_BROWSER_TEST"), reason="opt-in Chromium workflow")
def test_two_product_browser_release(env, base_ds, tmp_path):
    with env.db() as session:
        add_ruler(session, base_ds)
        session.commit()
    # Establish the pre-existing 7 Fr reference packs before the browser adds the 9 Fr SKU.
    for level in ("unit", "shelf"):
        env.as_user("engineer")
        variant = f"CVC-7020-20-1L:{level}:US-en"
        rid = env.c.post("/api/v1/labels/draft", json={"variant_id": variant}).json()["revision_id"]
        digest = env.c.post(f"/api/v1/labels/{rid}/verify").json()["artifact_hash"]
        sign(env, "ra", rid, digest)
        sign(env, "qa", rid, digest)
        assert release(env, rid).json()["status"] == "RELEASED"
        if level == "unit":
            # ADR-037: a pouch on the line carries its revision code, so the reference 7 Fr
            # pouch is a print job of the released artwork, not the bare proof.
            artwork = env.c.get(f"/api/v1/labels/{rid}/artwork").content
            code = RevisionCode.for_revision(rid, digest, "WO-REFERENCE-7FR")
            (tmp_path / "7fr-proof.pdf").write_bytes(
                build_print_job(artwork, code, "reference 7 Fr pouch")
            )
    for size, sku in [(7, "CVC-7020-20-1L"), (9, "CVC-7020-9F-20-1L")]:
        (tmp_path / f"{size}fr-token.png").write_bytes(mock_token_png(sku))
    env.app.mount("/", StaticFiles(directory=REPO_ROOT / "apps/web/dist", html=True))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(env.app, log_level="error"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            node = shutil.which("node")
            assert node, "Install Node to run the browser workflow"
            subprocess.run(  # noqa: S603 - repository-owned test and loopback fixture
                [
                    node,
                    str(REPO_ROOT / "scripts/check_browser_release.cjs"),
                    f"http://127.0.0.1:{port}",
                    str(tmp_path),
                ],
                check=True,
                timeout=300,
            )
        finally:
            server.should_exit = True
            thread.join(10)
    design_pack = tmp_path / "design-pack.zip"
    assert verify_pack(design_pack.read_bytes()) == []
    with zipfile.ZipFile(design_pack) as pack:
        decision = json.loads(pack.read("design/decision.json"))
        assert decision["option"] == "family"
        signatures = json.loads(pack.read("governance/approvals.json"))
        assert {a["role"] for a in signatures} == {"RA", "QA"}
        assert {a["artifact_hash"] for a in signatures} == set(decision["accepted_hashes"].values())
    summary = json.loads((tmp_path / "release.json").read_text())
    assert len(summary["revisions"]) == 8
    for index, rid in enumerate(summary["revisions"]):
        path = tmp_path / f"pack-{index}.zip"
        assert verify_pack(path.read_bytes()) == []
        with zipfile.ZipFile(path) as pack:
            assert summary["change"] in pack.read("change/eco.json").decode()
            assert rid in pack.read("audit/ledger_excerpt.json").decode()
            approvals = json.loads(pack.read("governance/approvals.json"))
            assert {a["role"] for a in approvals} == {"RA", "QA"}

    outcomes = json.loads((tmp_path / "operator-results.json").read_bytes())
    carton = tmp_path / "carton-pack.zip"
    assert not verify_pack(carton.read_bytes())
    with zipfile.ZipFile(carton) as z:
        events = json.loads(z.read("manufacturing/work_orders.json"))
        assert [e["payload"] for e in events if e["event_type"].startswith("PAIR_")] == outcomes
    with zipfile.ZipFile(design_pack) as z:
        assert json.loads(z.read("manufacturing/pair_checks.json"))[-1]["payload"] == outcomes[-1]
        digest = bytes_hash(z.read("artwork/label.pdf"))
        assert digest in decision["accepted_hashes"].values()
    kit = tmp_path / "study-kit.zip"
    collection_kit(design_pack, kit, None, 6)
    with zipfile.ZipFile(kit) as z:
        binding = json.loads(z.read("materials/binding.json"))
        assert binding["release_sha256"] == bytes_hash(design_pack.read_bytes())
        assert binding["decision"] == decision
        for member in binding["pair"]:
            source = member["variantsafe"]
            assert (
                bytes_hash(z.read("rehearsal/" + source))
                == binding["family_layout"][member["target"]]["pdf_hash"]
            )
    if target := os.getenv("VARIANTSAFE_BROWSER_OUTPUT"):
        destination = Path(target)
        destination.mkdir(parents=True, exist_ok=False)
        for file in (design_pack, carton, kit, tmp_path / "operator-results.json"):
            shutil.copyfile(file, destination / file.name)
