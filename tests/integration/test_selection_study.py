"""The test participants and returned designer files here are temporary test fixtures."""

import itertools
import json
import shutil
import zipfile

import pymupdf
import pytest
from scripts import selection_study as study


@pytest.fixture(scope="module")
def materials(tmp_path_factory):
    path = tmp_path_factory.mktemp("pouch-proofs") / "materials"
    study.prepare(path)
    return path


def test_handoff_and_counterbalance(materials):
    with zipfile.ZipFile(materials / "designer-handoff.zip") as packet:
        assert set(packet.namelist()) == {"7fr.pdf", "9fr.pdf", "BRIEF.md", "return.json"}
        assert packet.read("9fr.pdf") == (materials / "original-9fr.pdf").read_bytes()
    assert study.inspect_pdf(materials / "original-9fr.pdf") == study.inspect_pdf(
        materials / "variantsafe-9fr.pdf"
    )
    assert (materials / "original-9fr.pdf").read_bytes() != (
        materials / "variantsafe-9fr.pdf"
    ).read_bytes()
    orders = set()
    for slot in range(1, 7):
        trials = study.schedule(slot, True)
        assert len(trials) == 13 and trials[0]["condition"] == "control"
        orders.add(tuple(trials[i]["condition"] for i in (1, 5, 9)))
        for arm in ("original", "variantsafe", "designer"):
            pairs = {(t["target"], t["correct"]) for t in trials if t["condition"] == arm}
            assert pairs == set(itertools.product((7, 9), ("LEFT", "RIGHT")))
        for t in trials:
            assert t[t["correct"].lower()].endswith(f"{t['target']}fr.pdf")
    assert len(orders) == 6


def returned(materials, root):
    root.mkdir()
    for gauge in (7, 9):
        shutil.copyfile(materials / f"original-{gauge}fr.pdf", root / f"{gauge}fr.pdf")
    study.write_json(
        root / "return.json",
        dict(
            independent=True,
            saw_system_design_before_return=False,
            facilitator_content_reviewed=True,
            designer_code="TEST",
            role="test fixture",
            rationale="test tie",
        ),
    )
    return root


def test_confirmation_scoring_and_frozen_print_positions(materials, tmp_path):
    designer = returned(materials, tmp_path / "return")
    run = tmp_path / "run"
    study.freeze(materials, designer, "confirmation", 2, run)
    frozen = study.read_json(run / "freeze.json")
    assert study.score(run)["status"] == "NO_OBSERVATIONS"
    people = study.read_csv(run / "participants.csv", study.P_FIELDS)
    picks = study.read_csv(run / "first-picks.csv", study.T_FIELDS)
    for p in people:
        p.update(
            status="COMPLETE", consent="YES", role="test", experience="none", prior_exposure="NO"
        )
    study.write_csv(run / "participants.csv", study.P_FIELDS, people)
    for r in picks:
        t = frozen["allocations"][r["participant"]][int(r["trial"]) - 1]
        r.update(outcome=t["correct"], seconds="3")
        if t["condition"] == "designer" and t["target"] == 9:
            r["outcome"] = "LEFT" if t["correct"] == "RIGHT" else "RIGHT"
    study.write_csv(run / "first-picks.csv", study.T_FIELDS, picks)
    report = study.score(run)
    assert report["conditions"]["designer"]["wrong"] == 4
    assert report["conditions"]["designer"]["picks"] == 8
    assert report["paired_vs_baseline"]["designer"]["participant_bootstrap_95"] == [-0.5, -0.5]
    with pymupdf.open(run / "C001.pdf") as book:
        for page, t in zip(book, frozen["allocations"]["C001"], strict=True):
            for side, idx in [("left", 0), ("right", 1)]:
                clip = pymupdf.Rect(
                    idx * page.rect.width / 2, 0, (idx + 1) * page.rect.width / 2, page.rect.height
                )
                image = page.get_pixmap(clip=clip, dpi=200).tobytes("png")
                decoded = study.decode_gs1_datamatrix(image)
                assert decoded.elements == study.inspect_pdf(run / t[side])[1]
    picks[1].update(outcome="TIMEOUT", seconds="15")
    study.write_csv(run / "first-picks.csv", study.T_FIELDS, picks)
    assert study.score(run)["conditions"]["original"]["incomplete"] == {"TIMEOUT": 1}
    picks[1]["seconds"] = "nan"
    study.write_csv(run / "first-picks.csv", study.T_FIELDS, picks)
    with pytest.raises(ValueError, match="timing"):
        study.score(run)
    (run / "original-7fr.pdf").write_bytes(b"changed")
    with pytest.raises(ValueError, match="Frozen"):
        study.score(run)


def test_no_invented_designer_and_swapped_ids(materials, tmp_path):
    with pytest.raises(ValueError):
        study.freeze(materials, None, "pilot", 6, tmp_path / "missing")
    designer = returned(materials, tmp_path / "return")
    shutil.copyfile(designer / "7fr.pdf", designer / "9fr.pdf")
    with pytest.raises(ValueError, match="barcode differs"):
        study.freeze(materials, designer, "pilot", 6, tmp_path / "bad")
    assert not (tmp_path / "bad").exists()
    study.freeze(materials, None, "rehearsal", 1, tmp_path / "rehearsal")
    assert json.loads((tmp_path / "rehearsal/freeze.json").read_text())["mode"] == "rehearsal"
    with pytest.raises(ValueError, match="already exists"):
        study.freeze(materials, None, "rehearsal", 1, tmp_path / "rehearsal")


def check_released_study(pack, tmp):
    """Exercise actual release bytes and the 8 Fr counterexample, including the printed booklet."""
    from labeltwin.domain.hashing import bytes_hash
    from labeltwin.evidence.pack import build_pack

    release = tmp / "release.zip"
    release.write_bytes(pack)
    materials = tmp / "study-materials"
    study.prepare_release(release, materials)
    binding = study.read_json(materials / "binding.json")
    assert len(binding["family_layout"]) == 6
    assert binding["release_sha256"] == bytes_hash(pack)
    pair = binding["pair"]
    assert [item["prompt"] for item in pair] == [
        "Pick the 7 Fr, 20 cm, 1-lumen pouch.",
        "Pick the 8 Fr, 20 cm, 1-lumen pouch.",
    ]
    for item, pt in zip(pair, (13, 10), strict=True):
        src = binding["sources"][item["variantsafe"]]
        assert src["header_pt"] == pt
        assert src["pdf_hash"] == binding["decision"]["accepted_hashes"][src["variant_id"]]
        with zipfile.ZipFile(release) as archive:
            assert archive.read(src["member"]) == (materials / item["variantsafe"]).read_bytes()
    assert (materials / "selected-2.pdf").read_bytes() == (
        materials / "original-2.pdf"
    ).read_bytes()
    designer = tmp / "outside-designer-fixture"
    designer.mkdir()
    with zipfile.ZipFile(materials / "designer-handoff.zip") as packet:
        assert set(packet.namelist()) == {"pouch-1.pdf", "pouch-2.pdf", "return.json", "BRIEF.md"}
        for item in pair:
            assert packet.read(item["return_file"]) == (materials / item["original"]).read_bytes()
            (designer / item["return_file"]).write_bytes(packet.read(item["return_file"]))
        declaration = json.loads(packet.read("return.json"))
    declaration.update(
        independent=True,
        saw_system_design_before_return=False,
        facilitator_content_reviewed=True,
        designer_code="fixture",
        role="fixture",
        rationale="test baseline",
    )
    study.write_json(designer / "return.json", declaration)
    run = tmp / "bound-pilot"
    study.freeze(materials, designer, "pilot", 1, run)
    assert study.score(run)["status"] == "NO_OBSERVATIONS"
    frozen = study.read_json(run / "freeze.json")
    assert frozen["protocol_sha256"] == bytes_hash((run / "PROTOCOL.md").read_bytes())
    assert frozen["release_sha256"] == bytes_hash(pack)
    with pymupdf.open(run / "P001.pdf") as doc:
        for trial, page in zip(frozen["allocations"]["P001"], doc, strict=True):
            for side, half in (("left", 0), ("right", 1)):
                filename = trial[side]
                rect = pymupdf.Rect(
                    half * page.rect.width / 2, 95, (half + 1) * page.rect.width / 2, 460
                )
                with pymupdf.open(run / filename) as pdf:
                    orig = pdf[0].get_text("dict", flags=0)["blocks"][0]["lines"][0]["spans"][0]
                placed = page.get_text("dict", clip=rect, flags=0)["blocks"][0]["lines"][0][
                    "spans"
                ][0]
                assert placed["text"] == orig["text"]
                assert placed["size"] == pytest.approx(orig["size"], abs=0.01)
                assert frozen["stimuli"][filename]["pdf_hash"] == bytes_hash(
                    (run / filename).read_bytes()
                )

    for index, item in enumerate(pair):
        dest = materials / item["variantsafe"]
        saved = dest.read_bytes()
        # Substitute a different layout of the *same* SKU. Its GS1 identity still matches.
        with zipfile.ZipFile(release) as archive:
            wrong_key = ("sibling_original", "new_large")[index]
            dest.write_bytes(archive.read(f"design/proofs/{wrong_key}.pdf"))
        assert study.inspect_pdf(dest)[1] == study.inspect_pdf(run / item["variantsafe"])[1]
        with pytest.raises(ValueError, match="Source proof changed"):
            study.freeze(materials, None, "rehearsal", 1, tmp / f"swapped-{index}")
        dest.write_bytes(saved)
    with zipfile.ZipFile(release) as archive:
        members = {n: archive.read(n) for n in archive.namelist() if n != "manifest.json"}
    change = json.loads(members["change/change_request.json"])
    change["status"] = "AUTHORING"
    members["change/change_request.json"] = json.dumps(change).encode()
    partial = tmp / "partial.zip"
    partial.write_bytes(build_pack(members, {}))
    with pytest.raises(ValueError, match="completed release"):
        study.prepare_release(partial, tmp / "partial-kit")
