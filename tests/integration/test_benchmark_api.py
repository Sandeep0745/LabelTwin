"""GET /benchmarks and /benchmarks/{run_id} (PROJECT.md §6.1; FR-75 Benchmark Dashboard): read-only,
every run labelled by kind, manifest re-checked on every request, run IDs validated."""

import json
import shutil
from pathlib import Path

from fastapi.testclient import TestClient

from labeltwin_api.config import REPO_ROOT
from labeltwin_api.routes.benchmarks import evaluation_dir

REAL = REPO_ROOT / "artifacts" / "evaluation"
PRE = "20261122-ccbe61b-20261122-heldout"
EXTRAS = "20261122-b9b5ac8-20261122-heldout-POSTHOC-extras2"


def test_lists_every_committed_run_with_its_kind(client: TestClient) -> None:
    runs = {r["run_id"]: r for r in client.get("/api/v1/benchmarks").json()}
    assert runs[PRE]["kind"] == "PRE_REGISTERED" and runs[PRE]["dirty"] is False
    assert runs[f"{PRE}-rerun2"]["kind"] == "REPRODUCIBILITY_RERUN"
    assert runs[EXTRAS]["kind"] == "POST_HOC"
    assert runs["20261122-88b8692-20261122-heldout-POSTHOC"]["kind"] == "POST_HOC"
    assert {r["kind"] for r in runs.values() if r["split"] == "dev"} == {"DEV_SELF_TEST"}
    assert [r for r in runs.values() if r["kind"] == "PRE_REGISTERED"] == [runs[PRE]]


def test_pre_registered_run_verifies_and_shows_its_headline(client: TestClient) -> None:
    r = client.get(f"/api/v1/benchmarks/{PRE}").json()
    assert r["manifest"] == {"files": 14, "verified": True, "mismatched": [], "unlisted": []}
    t1 = r["summary"]["T1"]["F_label_blocking_recall"]
    assert (t1["x"], t1["n"]) == (191, 192)
    assert r["cluster_ci"] is None  # cluster intervals were added POST-HOC
    assert "headline" in r["kind_label"]


def test_post_hoc_run_carries_b3_and_cluster_intervals(client: TestClient) -> None:
    r = client.get(f"/api/v1/benchmarks/{EXTRAS}").json()
    assert r["manifest"]["verified"] is True
    assert r["summary"]["T2"]["existing_element_recall_B3"]["x"] == 340
    assert "POST-HOC" in r["cluster_ci"]["note"] and "POST-HOC" in r["kind_label"]


def test_run_ids_are_validated(client: TestClient) -> None:
    # "/benchmarks/.." is normalised by the client to "/api/v1" and never reaches the handler.
    assert client.get("/api/v1/benchmarks/..").status_code == 404
    for bad in ("not-a-run", f"{PRE}..", "20261122-ccbe61b-20261122-heldout-x.y", "%2e%2e"):
        r = client.get(f"/api/v1/benchmarks/{bad}")
        assert r.status_code == 400 and r.json()["error"]["code"] == "BAD_RUN_ID", bad
    r = client.get("/api/v1/benchmarks/20991231-abcdef0-1-heldout")
    assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"


def test_tampered_or_padded_run_is_reported_not_hidden(client: TestClient, tmp_path: Path) -> None:
    shutil.copytree(REAL / PRE, tmp_path / PRE)
    client.app.dependency_overrides[evaluation_dir] = lambda: tmp_path  # type: ignore[attr-defined]
    summary = tmp_path / PRE / "ci_summary.json"
    doc = json.loads(summary.read_text(encoding="utf-8"))
    doc["T1"]["F_label_blocking_recall"]["x"] = 192  # quietly "improve" the headline
    summary.write_text(json.dumps(doc), encoding="utf-8", newline="\n")
    (tmp_path / PRE / "extra.csv").write_text("x\n", encoding="utf-8")
    m = client.get(f"/api/v1/benchmarks/{PRE}").json()["manifest"]
    assert m["verified"] is False
    assert m["mismatched"] == ["ci_summary.json"] and m["unlisted"] == ["extra.csv"]


def test_benchmarks_are_read_only(client: TestClient) -> None:
    for method in ("post", "put", "delete"):
        r = getattr(client, method)(f"/api/v1/benchmarks/{PRE}", headers={"X-LabelTwin-CSRF": "1"})
        assert r.status_code == 405, method


def test_untagged_heldout_run_counts_as_headline_only_if_it_matches_the_preregistration(
    client: TestClient, tmp_path: Path
) -> None:
    """A clean, untagged held-out run is PRE_REGISTERED only when its frozen inputs equal the
    pre-registered ones; a run on later inputs, or one made outside git, is a LATER_RUN."""
    later_inputs = "20261207-abcdef0-20261122-heldout"
    outside_git = "20261207-nogit-20261122-heldout"
    for name in (PRE, later_inputs, outside_git):
        shutil.copytree(REAL / PRE, tmp_path / name)
    frozen = tmp_path / later_inputs / "frozen_manifest.json"
    doc = json.loads(frozen.read_text(encoding="utf-8"))
    doc["inputs"]["data_files"] = "sha256:" + "0" * 64
    frozen.write_text(json.dumps(doc), encoding="utf-8", newline="\n")
    client.app.dependency_overrides[evaluation_dir] = lambda: tmp_path  # type: ignore[attr-defined]
    kinds = {r["run_id"]: r["kind"] for r in client.get("/api/v1/benchmarks").json()}
    assert kinds == {PRE: "PRE_REGISTERED", later_inputs: "LATER_RUN", outside_git: "LATER_RUN"}
