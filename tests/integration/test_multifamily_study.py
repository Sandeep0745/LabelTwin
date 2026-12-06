import json
import sqlite3

import pytest
from scripts.multifamily_study import allocate, demo, finish, freeze, schedule

from labeltwin.domain.perception import Observation


def test_collection_lifecycle(tmp_path):
    source = tmp_path / "inputs"
    demo(source)
    db = tmp_path / "run.sqlite"
    freeze(source / "study.json", db, 500)
    with sqlite3.connect(db) as conn:
        config, plan = allocate(conn, "participant-1", "pilot")
        held = config["families"][-1]["digest"]
        assert all(t["family_hash"] != held for t in plan)
        assert [t["phase"] for t in plan[:2]] == ["practice"] * 2
        assert all(len(t["presented"]) == (6 if t["task"] == "pick" else 1) for t in plan)
        for idx, trial in enumerate(plan):
            with conn:
                conn.execute("INSERT INTO trials VALUES (?,?,?,NULL)", ("participant-1", idx, 0))
            if idx == 2:
                assert allocate(conn, "participant-1", "pilot")[1] == plan
            answer = {"selected_index": 0} if trial["task"] == "pick" else {"match_response": True}
            finish(conn, "participant-1", idx, trial, config, 501 if idx == 2 else 42, **answer)
        with pytest.raises(ValueError, match="another phase"):
            allocate(conn, "participant-1", "confirmation")
        rows = [
            Observation.model_validate_json(r)
            for (r,) in conn.execute("SELECT result FROM trials ORDER BY idx")
        ]
        assert len(rows) == len(plan)
        assert all(r.origin == "simulation" for r in rows)
        assert rows[2].outcome == "timeout"
        assert rows[2].selected_index is None and rows[2].match_response is None
        confirms = [schedule(config, "confirmation", i) for i in range(3)]
        for f in config["families"]:
            arms = []
            for trials in confirms:
                subset = [t for t in trials if t["family_hash"] == f["digest"]]
                assert len({t["condition"] for t in subset}) == 1
                arms.append(subset[0]["condition"])
            assert len(set(arms)) == 3
        assert json.loads(json.dumps(plan)) == schedule(config, "pilot", 0)


def test_frozen_viewing_conditions_and_denominators(tmp_path):
    import pymupdf
    from PIL import Image, ImageEnhance
    from scripts.evaluate_study import read_trials
    from scripts.multifamily_study import LIGHTS, display_png

    from labeltwin.domain.hashing import bytes_hash

    folder = tmp_path / "inputs"
    demo(folder)
    path = folder / "study.json"
    manifest = json.loads(path.read_text())
    manifest["trial_design"] = dict(
        distances_cm=[30, 60],
        repetitions=2,
        catch_per_family=1,
        filler_per_family=1,
        practice_per_block=2,
    )
    for family in manifest["families"]:
        for row in family["rows"]:
            row["captures"] = []
            with pymupdf.open(folder / row["file"]) as doc:
                pix = doc[0].get_pixmap()
                image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            for distance in (30, 60):
                for i, light in enumerate(LIGHTS):
                    name = f"{row['file']}-{distance}-{light}.png"
                    ImageEnhance.Brightness(
                        image.resize((250 if distance == 30 else 150, 100))
                    ).enhance(1 - i / 4).save(folder / name)
                    row["captures"].append(
                        dict(
                            lighting=light,
                            distance_cm=distance,
                            file=name,
                            provenance="software fixture",
                        )
                    )
    path.write_text(json.dumps(manifest))
    db = tmp_path / "run.sqlite"
    freeze(path, db, 500)
    with sqlite3.connect(db) as conn:
        config, plan = allocate(conn, "dummy", "confirmation")
        for idx, t in enumerate(plan):
            conn.execute("INSERT INTO trials VALUES (?,?,?,NULL)", ("dummy", idx, 0))
            answer = (
                dict(
                    selected_index=next(
                        i for i, a in enumerate(t["presented"]) if a["sku"] == t["target_sku"]
                    )
                )
                if t["task"] == "pick"
                else dict(match_response=t["presented"][0]["sku"] == t["target_sku"])
            )
            finish(conn, "dummy", idx, t, config, 100, **answer)
            for a, h in zip(t["presented"], t["stimulus_hashes"], strict=True):
                name = f"{a['sku']}-{t['condition']}.pdf-{t['distance_cm']}-{t['lighting']}.png"
                assert display_png(conn, h) == (folder / name).read_bytes()
                assert bytes_hash((folder / name).read_bytes()) == h
                assert (
                    conn.execute("SELECT pdf FROM assets WHERE hash=?", (h,)).fetchone()[0]
                    == (folder / name).read_bytes()
                )
        study = dict(
            config,
            sessions=[dict(participant_id="dummy", phase="confirmation", slot=0, allocation=plan)],
            observations=[
                json.loads(r) for (r,) in conn.execute("select result from trials order by idx")
            ],
        )
    _, _, rows, counts = read_trials(study)
    assert len(rows) == 72 and counts["prespecified_catches"] == 3
    trace = counts["trial_trace"]
    assert len(trace) == 82 and sum(r["included"] for r in trace) == 72
    assert {r["practice_block"] for r in trace if r["reason"] == "practice"} == {1, 2}
    plan[-1]["distance_cm"] = 999
    with pytest.raises(ValueError, match="frozen schedule"):
        read_trials(study)
    manifest["families"][0]["rows"][0]["captures"].pop()
    path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="incomplete lighting"):
        freeze(path, tmp_path / "invalid.sqlite", 500)
