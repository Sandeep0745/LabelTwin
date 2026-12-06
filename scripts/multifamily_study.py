"""Offline, single-station VariantSafe collection. See docs/selection-study/multifamily.md."""

import argparse
import base64
import io
import json
import random
import sqlite3
import time
from contextlib import closing
from pathlib import Path

import pymupdf
from PIL import Image

from labeltwin.domain.hashing import bytes_hash, content_hash
from labeltwin.domain.perception import Artwork, Family, Observation

ARMS = ("original", "designer", "variantsafe")
LIGHTS = ("bright", "dim", "glare")
PHASES = ("pilot", "training", "confirmation")


def demo(folder):
    folder.mkdir(parents=True, exist_ok=False)
    families = []
    for i, name in enumerate(("Catheter", "Suture", "Screw")):
        rows = []
        for arm in ARMS:
            for size in range(1, 7):
                sku = f"{name}-{size}"
                path = f"{sku}-{arm}.pdf"
                doc = pymupdf.open()
                page = doc.new_page(width=250, height=100)
                page.insert_text((12, 24), "SYNTHETIC STUDY FIXTURE", fontsize=9)
                page.insert_text((12, 65), sku, fontsize=14 + ARMS.index(arm) * 2)
                doc.save(folder / path, no_new_id=True)
                doc.close()
                rows.append(dict(sku=sku, arm=arm, file=path, prompt=sku))
        families.append(dict(id=name, held_out=i == 2, rows=rows))
    (folder / "study.json").write_text(json.dumps(dict(simulated=True, families=families)))


def freeze(source, db, deadline_ms):
    config = json.loads(source.read_text(encoding="utf-8-sig"))
    if deadline_ms <= 0 or type(config["simulated"]) is not bool:
        raise ValueError("invalid deadline or simulated flag")
    design = config.get("trial_design")
    if design is None and not config["simulated"]:
        raise ValueError("human studies require a frozen trial_design and condition captures")
    if design is not None:
        distances = design["distances_cm"]
        if (
            len(distances) != 2
            or any(type(d) is not int or d <= 0 for d in distances)
            or len(set(distances)) != 2
            or any(
                type(design[k]) is not int or design[k] < 1
                for k in (
                    "repetitions",
                    "catch_per_family",
                    "filler_per_family",
                    "practice_per_block",
                )
            )
        ):
            raise ValueError("invalid trial design")
    assets, families = {}, []
    captures = {}
    used = set()
    for item in config["families"]:
        layouts = {arm: {} for arm in ARMS}
        prompts = {}
        if type(item["held_out"]) is not bool:
            raise ValueError("held_out must be boolean")
        for row in item["rows"]:
            sku, arm = row["sku"], row["arm"]
            pdf = (source.parent / row["file"]).read_bytes()
            with pymupdf.open(stream=pdf, filetype="pdf") as doc:
                if len(doc) != 1:
                    raise ValueError("each stimulus must be one printable page")
            digest = bytes_hash(pdf)
            assets[digest] = pdf
            if sku in layouts[arm] or not row["prompt"].strip():
                raise ValueError("duplicate stimulus or empty prompt")
            if prompts.setdefault(sku, row["prompt"]) != row["prompt"]:
                raise ValueError("inconsistent prompt for SKU")
            layouts[arm][sku] = Artwork(sku=sku, variant_id=f"{sku}:{arm}", pdf_hash=digest)
            if design is not None:
                refs = {}
                for cap in row["captures"]:
                    key = f"{cap['lighting']}/{cap['distance_cm']}"
                    data = (source.parent / cap["file"]).read_bytes()
                    h = bytes_hash(data)
                    with Image.open(io.BytesIO(data)) as im:
                        if im.format != "PNG" or im.width > 275 or im.height > 170:
                            raise ValueError("expected display-ready PNG up to 275 x 170")
                        im.verify()
                    if h in used or key in refs or not cap["provenance"].strip():
                        raise ValueError("duplicate capture or missing provenance")
                    used.add(h)
                    assets[h] = data
                    refs[key] = dict(hash=h, provenance=cap["provenance"])
                if set(refs) != {f"{light}/{d}" for light in LIGHTS for d in distances}:
                    raise ValueError("incomplete lighting/distance capture inventory")
                captures.setdefault(item["id"], {}).setdefault(arm, {})[sku] = refs
        skus = set(prompts)
        if len(skus) < 6 or any(set(layout) != skus for layout in layouts.values()):
            raise ValueError("all arms require the same six or more SKUs")
        if len(set(prompts.values())) != len(prompts):
            raise ValueError("target prompts must distinguish the SKUs")
        artwork = tuple(layouts[a][s] for a in ARMS for s in sorted(skus))
        family = Family(
            schema_version="1",
            family_id=item["id"],
            artwork=artwork,
            release_hash=content_hash(item) if config["simulated"] else item["release_hash"],
        )
        families.append(
            dict(
                family=family.model_dump(mode="json"),
                digest=family.digest(),
                held_out=item["held_out"],
                prompts=prompts,
                layouts={
                    a: {s: p.model_dump() for s, p in layout.items()}
                    for a, layout in layouts.items()
                },
            )
        )
    if (
        len({f["family"]["family_id"] for f in families}) != len(families)
        or sum(not f["held_out"] for f in families) < 2
        or not any(f["held_out"] for f in families)
    ):
        raise ValueError("use unique families, two training families and a held-out family")
    config = dict(families=families, simulated=config["simulated"], deadline_ms=deadline_ms)
    if design is not None:
        config.update(trial_design=design, captures=captures, schedule_version=2)
    db.touch(exist_ok=False)
    try:
        with closing(sqlite3.connect(db)) as conn, conn:
            conn.executescript("""
            CREATE TABLE protocol(data TEXT);
            CREATE TABLE assets(hash TEXT PRIMARY KEY, pdf BLOB);
            CREATE TABLE sessions(person TEXT PRIMARY KEY, phase TEXT, slot INTEGER, plan TEXT);
            CREATE TABLE trials(person TEXT, idx INTEGER, start INTEGER, result TEXT,
                                PRIMARY KEY(person,idx));
            """)
            conn.execute("INSERT INTO protocol VALUES (?)", (json.dumps(config),))
            conn.executemany("INSERT INTO assets VALUES (?,?)", assets.items())
    except Exception:
        db.unlink(missing_ok=True)
        raise


def schedule(config, phase, slot):
    run = content_hash(config)
    rng = random.Random(f"{run}/{phase}/{slot}")  # noqa: S311
    practice, scored = [], []
    for i, f in enumerate(config["families"]):
        if f["held_out"] and phase != "confirmation":
            continue
        arm = ARMS[(slot + i) % 3]
        layout = f["layouts"][arm]
        design = config.get("trial_design")
        cells = [(light, None) for light in LIGHTS]
        if design:
            cells = [
                (light, d)
                for _ in range(design["repetitions"])
                for light in LIGHTS
                for d in design["distances_cm"]
            ]
        family_trials = []
        for j, (light, distance) in enumerate(cells):
            array = rng.sample(sorted(layout), 6)
            target = rng.choice(array)
            base = dict(
                schema_version="1",
                run_id=run,
                family_hash=f["digest"],
                phase=phase,
                condition=arm,
                lighting=light,
                target_sku=target,
            )
            pick = dict(base, task="pick", presented=[layout[s] for s in array])
            match = (slot + i + j + (j // (len(LIGHTS) * 2) if design else 0)) % 2 == 0
            verify = dict(
                base,
                task="verify",
                presented=[
                    layout[target if match else rng.choice([s for s in array if s != target])]
                ],
            )
            if design:
                for t in (pick, verify):
                    refs = config["captures"][f["family"]["family_id"]][arm]
                    t.update(
                        trial_role="scored",
                        distance_cm=distance,
                        stimulus_hashes=[
                            refs[a["sku"]][f"{light}/{distance}"]["hash"] for a in t["presented"]
                        ],
                    )
                family_trials.extend((pick, verify))
            scored.extend((pick, verify))
            if not design and not practice:
                practice = [dict(t, phase="practice") for t in (pick, verify)]
        if design:
            for role in ("catch", "filler"):
                for _ in range(design[role + "_per_family"]):
                    scored.append(dict(rng.choice(family_trials), trial_role=role))
            if not practice:
                practice = [
                    dict(
                        rng.choice(family_trials),
                        phase="practice",
                        trial_role="practice",
                        practice_block=b,
                    )
                    for b in (1, 2)
                    for _ in range(design["practice_per_block"])
                ]
    rng.shuffle(scored)
    return practice + scored


def allocate(conn, person, phase):
    if not person.strip() or phase not in PHASES:
        raise ValueError("participant ID and valid phase required")
    config = json.loads(conn.execute("SELECT data FROM protocol").fetchone()[0])
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        existing = conn.execute(
            "SELECT phase,plan FROM sessions WHERE person=?", (person,)
        ).fetchone()
        if existing:
            if existing[0] != phase:
                raise ValueError("participant already allocated to another phase")
            return config, json.loads(existing[1])
        slot = conn.execute("SELECT COUNT(*) FROM sessions WHERE phase=?", (phase,)).fetchone()[0]
        plan = schedule(config, phase, slot)
        conn.execute(
            "INSERT INTO sessions VALUES (?,?,?,?)", (person, phase, slot, json.dumps(plan))
        )
    return config, plan


def finish(conn, person, idx, trial, config, elapsed, **answer):
    outcome = "answered" if answer else "incomplete"
    if elapsed >= config["deadline_ms"]:
        outcome, answer = "timeout", {}
    obs = Observation(
        **(trial | {"presented": tuple(trial["presented"])}),
        participant_id=person,
        trial_id=str(idx + 1),
        origin="simulation" if config["simulated"] else "human",
        outcome=outcome,
        elapsed_ms=elapsed,
        **answer,
    )
    with conn:
        conn.execute(
            "UPDATE trials SET result=? WHERE person=? AND idx=? AND result IS NULL",
            (obs.model_dump_json(), person, idx),
        )


def display_png(conn, digest):
    row = conn.execute("SELECT pdf FROM assets WHERE hash=?", (digest,)).fetchone()
    if not row or bytes_hash(row[0]) != digest or not row[0].startswith(b"\x89PNG"):
        raise ValueError("verified PNG unavailable")
    return row[0]


def collect(conn, person, phase):
    import tkinter as tk

    config, plan = allocate(conn, person, phase)
    root = tk.Tk()
    root.title("VariantSafe selection study")
    prompts = {f["digest"]: f["prompts"] for f in config["families"]}

    def clear():
        for widget in root.winfo_children():
            widget.destroy()

    def next_trial():
        clear()
        for idx, trial in enumerate(plan):
            row = conn.execute(
                "SELECT start,result FROM trials WHERE person=? AND idx=?", (person, idx)
            ).fetchone()
            if row is None:
                break
            if row[1] is None:
                finish(conn, person, idx, trial, config, max(0, time.time_ns() // 1000000 - row[0]))
        else:
            tk.Label(root, text="Session complete").pack()
            return
        tk.Label(
            root, text=f"Trial {idx + 1} of {len(plan)} · {trial['phase']} · {trial['lighting']}"
        ).pack()
        images = []
        for pos, art in enumerate(trial["presented"]):
            if trial.get("stimulus_hashes"):
                digest = trial["stimulus_hashes"][pos]
                png = display_png(conn, digest)
                images.append(tk.PhotoImage(data=base64.b64encode(png)))
                continue
            pdf = conn.execute(
                "SELECT pdf FROM assets WHERE hash=?", (art["pdf_hash"],)
            ).fetchone()[0]
            if bytes_hash(pdf) != art["pdf_hash"]:
                raise ValueError("stimulus hash mismatch")
            with pymupdf.open(stream=pdf, filetype="pdf") as doc:
                page = doc[0]
                scale = min(275 / page.rect.width, 170 / page.rect.height)
                pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale))
                images.append(tk.PhotoImage(data=base64.b64encode(pix.tobytes("png"))))

        def show():
            clear()
            prompt = prompts[trial["family_hash"]][trial["target_sku"]]
            pick = trial["task"] == "pick"
            tk.Label(
                root,
                text=("Pick " if pick else "Does this match ") + prompt + ("" if pick else "?"),
            ).pack()
            grid = tk.Frame(root)
            grid.pack()

            def done(**answer):
                root.after_cancel(timer)
                finish(
                    conn,
                    person,
                    idx,
                    trial,
                    config,
                    (time.monotonic_ns() - started) // 1000000,
                    **answer,
                )
                next_trial()

            for n, img in enumerate(images):
                widget = (
                    tk.Button(grid, image=img, command=lambda k=n: done(selected_index=k))
                    if pick
                    else tk.Label(grid, image=img)
                )
                widget.image = img
                widget.grid(row=n // 3, column=n % 3)
            if not pick:
                for label, value in (("Match", True), ("Mismatch", False)):
                    tk.Button(
                        root, text=label, command=lambda v=value: done(match_response=v)
                    ).pack()
            with conn:
                conn.execute(
                    "INSERT INTO trials VALUES (?,?,?,NULL)",
                    (person, idx, time.time_ns() // 1000000),
                )
            root.update_idletasks()
            started = time.monotonic_ns()
            timer = root.after(config["deadline_ms"], done)

        tk.Button(root, text="Start timed trial", command=show).pack()

    next_trial()
    root.mainloop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmd = parser.add_subparsers(dest="cmd", required=True)
    cmd.add_parser("demo").add_argument("folder", type=Path)
    f = cmd.add_parser("freeze")
    f.add_argument("source", type=Path)
    f.add_argument("db", type=Path)
    f.add_argument("--deadline-ms", type=int, default=15000)
    p = cmd.add_parser("collect")
    p.add_argument("db", type=Path)
    p.add_argument("person")
    p.add_argument("phase", choices=PHASES)
    recover = cmd.add_parser("image")
    recover.add_argument("db", type=Path)
    recover.add_argument("digest")
    recover.add_argument("out", type=Path)
    p = cmd.add_parser("export")
    p.add_argument("db", type=Path)
    args = parser.parse_args()
    if args.cmd == "demo":
        demo(args.folder)
    elif args.cmd == "freeze":
        freeze(args.source, args.db, args.deadline_ms)
    else:
        with closing(sqlite3.connect(args.db.resolve().as_uri() + "?mode=rw", uri=True)) as conn:
            if args.cmd == "collect":
                collect(conn, args.person, args.phase)
            elif args.cmd == "image":
                png = display_png(conn, args.digest)
                with args.out.open("xb") as stream:
                    stream.write(png)
            else:
                data = json.loads(conn.execute("SELECT data FROM protocol").fetchone()[0])
                data["sessions"] = [
                    dict(participant_id=p, phase=h, slot=s, allocation=json.loads(a))
                    for p, h, s, a in conn.execute("SELECT * FROM sessions ORDER BY phase,slot")
                ]
                data["observations"] = [
                    json.loads(r)
                    for (r,) in conn.execute(
                        "SELECT result FROM trials WHERE result IS NOT NULL ORDER BY person,idx"
                    )
                ]
                print(json.dumps(data, ensure_ascii=True))


if __name__ == "__main__":
    main()
