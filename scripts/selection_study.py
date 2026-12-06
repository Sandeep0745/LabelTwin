"""Prepare, freeze and score the Phase 4 printed-pouch selection study."""

import argparse
import csv
import itertools
import json
import math
import os
import random
import shutil
import tempfile
import zipfile
from collections import Counter
from contextlib import ExitStack, contextmanager
from datetime import date
from pathlib import Path
from statistics import mean, median

import pymupdf

from labeltwin.compiler.model import RuleSet, VariantContext
from labeltwin.domain.hashing import bytes_hash, content_hash
from labeltwin.evidence.study import release_stimuli
from labeltwin.rules.loader import load_dataset
from labeltwin.verification.barcode import decode_gs1_datamatrix
from labeltwin_api.services.base_state import design_family
from labeltwin_api.services.labels import author
from labeltwin_api.services.sibling_impact import PouchProposal, proposed_family

DOCS = Path(__file__).resolve().parents[1] / "docs/selection-study"
OLD, CONTROL = "CVC-7020-20-1L", "CVC-7020-15-3L"
LIMIT = 15
MODES = ("rehearsal", "pilot", "confirmation")
P_FIELDS = ["run", "participant", "status", "consent", "role", "experience", "prior_exposure"]
T_FIELDS = ["run", "participant", "trial", "outcome", "seconds", "reason"]
EXPERIENCE = ("none", "some", "professional")


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_csv(path, fields, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fields)
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path, fields):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(stream)
        if rows.fieldnames != fields:
            raise ValueError(f"{path.name}: unexpected columns")
        return list(rows)


def hashes(folder, names):
    return {name: bytes_hash((folder / name).read_bytes()) for name in sorted(names)}


@contextmanager
def new_folder(out):
    if out.exists():
        raise ValueError(f"{out} already exists; choose a new directory")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "packet"
        stage.mkdir()
        yield stage
        stage.rename(out)


def prepare(out):
    ds = load_dataset()
    change = PouchProposal(french_size=9, length_cm=20, lumen_count=1)
    family = proposed_family(ds.family, change, ds.baseline.revision)
    new = family.skus[-1]
    large = design_family(ds.family, {"sku": new.model_dump(), "emphasize": [new.id]})
    sources = {}
    with new_folder(out) as folder:
        for name, fam, sku in [
            ("original-7fr.pdf", ds.family, OLD),
            ("original-9fr.pdf", family, new.id),
            ("variantsafe-9fr.pdf", large, new.id),
            ("control-7fr.pdf", ds.family, CONTROL),
        ]:
            a = author(
                ds,
                fam,
                RuleSet.active(ds.rules),
                VariantContext(sku, "unit", "US", "en"),
                date(2026, 12, 2),
            )
            if not a.rendered:
                raise ValueError(a.blocked_reason)
            (folder / name).write_bytes(a.rendered.pdf)
            header = a.rendered.layout.placed[0]
            sources[name] = {
                "sku": sku,
                "header_pt": header.size,
                "pdf_hash": a.rendered.artifact_hash,
            }
        write_json(folder / "sources.json", sources)
        designer_handoff(folder, legacy_pair(), (DOCS / "DESIGNER.md").read_text(encoding="utf-8"))
        shutil.copyfile(DOCS / "PROTOCOL.md", folder / "PROTOCOL.md")


def legacy_pair():
    return [
        {
            "target": g,
            "original": f"original-{g}fr.pdf",
            "variantsafe": f"variantsafe-{g}fr.pdf" if g == 9 else "original-7fr.pdf",
            "designer": f"designer-{g}fr.pdf",
            "return_file": f"{g}fr.pdf",
            "prompt": f"Pick the {g} Fr, 20 cm, single-lumen pouch.",
        }
        for g in (7, 9)
    ]


def designer_handoff(folder, pair, brief, origin=None):
    declaration = dict(
        designer_code="",
        role="",
        rationale="",
        independent=False,
        saw_system_design_before_return=None,
        facilitator_content_reviewed=False,
    )
    if origin is not None:
        declaration["original_hashes"] = origin
    with zipfile.ZipFile(folder / "designer-handoff.zip", "w", zipfile.ZIP_DEFLATED) as packet:
        for item in pair:
            packet.write(folder / item["original"], item["return_file"])
        packet.writestr("BRIEF.md", brief)
        packet.writestr("return.json", json.dumps(declaration, indent=2))


def prepare_release(release, out, sibling=None):
    with new_folder(out) as folder:
        shutil.copyfile(release, folder / "release.zip")
        binding, files = release_stimuli(folder / "release.zip", sibling)
        for name, pdf in files.items():
            (folder / name).write_bytes(pdf)
        write_json(folder / "binding.json", binding)
        write_json(folder / "sources.json", binding["sources"])
        pair = binding["pair"]
        brief = (
            "Design these two synthetic unit pouches to help someone pick the requested "
            "variant quickly and accurately. They will appear together at actual size. "
            "You may change either, both or neither. Preserve print dimensions, required "
            "content, identifiers, barcode quiet zones and symbols. Keep colour supplementary. "
            "Work independently from these originals. Return both single-page PDFs with the "
            "same filenames and complete return.json with your role, code and rationale. "
            "The facilitator completes the content-review field after checking both PDFs."
        )
        designer_handoff(
            folder,
            pair,
            brief,
            {
                item["return_file"]: binding["sources"][item["original"]]["pdf_hash"]
                for item in pair
            },
        )
        template = (DOCS / "PROTOCOL.md").read_text(encoding="utf-8-sig")
        procedure = template.split("## Before collecting data", 1)[1].split("## Commands from", 1)[
            0
        ]
        protocol = (
            "# Release-bound pouch selection study\n\n"
            f"Family: {binding['family']}. Change: {binding['change_id']}. "
            f"Compare {pair[0]['target']} and {pair[1]['target']} at actual size. "
            "Use the original pair, the selected Studio layout and the independent "
            "designer's returned pair. See binding.json for the exact proof hashes. "
            "Run the separate orientation trial as printed.\n\n## Before collecting data"
            + procedure.replace("both target gauges", "both target pouches")
        )
        (folder / "PROTOCOL.md").write_text(protocol, encoding="utf-8")


def inspect_pdf(path):
    with pymupdf.open(path) as doc:
        if len(doc) != 1:
            raise ValueError(f"{path.name} must have one page")
        page = doc[0]
        png = page.get_pixmap(dpi=300).tobytes("png")
        symbol = decode_gs1_datamatrix(png)
        if not symbol.is_gs1 or not symbol.elements:
            raise ValueError(f"{path.name}: unreadable GS1 identifier")
        return tuple(page.rect), symbol.elements


def schedule(slot, full, binding=None):
    pair = binding["pair"] if binding else legacy_pair()
    arms = ("original", "variantsafe", "designer") if full else ("original", "variantsafe")
    orders = list(itertools.permutations(arms))
    order = orders[(slot - 1) % len(orders)]
    rng = random.Random(42000 + slot)  # noqa: S311 - reproducible allocation
    trials = []

    def add(condition, gauge, side, left, right, prompt):
        trials.append(
            dict(
                trial=len(trials) + 1,
                condition=condition,
                target=gauge,
                correct=side,
                left=left,
                right=right,
                prompt=prompt,
            )
        )

    control_side = "LEFT" if slot % 2 else "RIGHT"
    control = (
        binding["control"]
        if binding
        else {
            "target": 7,
            "file": "control-7fr.pdf",
            "prompt": "Pick the 15 cm, three-lumen pouch.",
        }
    )
    files = [control["file"], pair[1]["original"]]
    if control_side == "RIGHT":
        files.reverse()
    prompt = (
        f"Point to the pouch on the {control_side.lower()}."
        if control.get("direction_only")
        else control["prompt"]
    )
    add("control", control["target"], control_side, *files, prompt)
    for arm in order:
        assignments = list(itertools.product(range(2), ("LEFT", "RIGHT")))
        rng.shuffle(assignments)
        for index, side in assignments:
            target = pair[index]
            files = [target[arm], pair[1 - index][arm]]
            if side == "RIGHT":
                files.reverse()
            add(arm, target["target"], side, *files, target["prompt"])
    return trials


def booklet(folder, participant, trials):
    mm = 72 / 25.4
    with ExitStack() as stack:
        sources = {
            n: stack.enter_context(pymupdf.open(folder / n))
            for n in {t[k] for t in trials for k in ("left", "right")}
        }
        doc = stack.enter_context(pymupdf.open())
        for t in trials:
            page = doc.new_page(width=297 * mm, height=210 * mm)
            page.insert_text(
                (18 * mm, 19 * mm), f"{participant}    /    Trial {t['trial']}", fontsize=13
            )
            for key, center in (("left", 80), ("right", 217)):
                src = sources[t[key]]
                w, h = src[0].rect.width, src[0].rect.height
                x, y = center * mm - w / 2, 102 * mm - h / 2
                page.show_pdf_page(pymupdf.Rect(x, y, x + w, y + h), src, 0)
            page.draw_line((18 * mm, 191 * mm), (68 * mm, 191 * mm), width=0.6)
            page.insert_text((18 * mm, 197 * mm), "50 mm print check", fontsize=8)
        doc.save(folder / f"{participant}.pdf", garbage=4, deflate=True)


def recording_forms(folder, allocations, mode):
    with pymupdf.open() as doc:
        for pid, trials in allocations.items():
            page = doc.new_page(width=595, height=842)
            page.insert_text((38, 46), "First-pick recording sheet", fontsize=22)
            page.insert_text(
                (38, 72), f"{pid}   /   {mode.upper()}   /   Organizer copy", fontsize=12
            )
            page.insert_text(
                (38, 105),
                "Role _____________________   Experience: none / some / professional",
                fontsize=10,
            )
            page.insert_text(
                (38, 128),
                "Consent: yes / no     Prior exposure: yes / no     Session: complete / stopped",
                fontsize=10,
            )
            page.insert_text(
                (38, 162),
                "Read the prompt. Reveal both pouches. Time the first point. Limit: 15 seconds.",
                fontsize=10,
            )
            headings = [
                (38, "Trial"),
                (78, "Prompt"),
                (328, "First pick or status"),
                (459, "Seconds"),
            ]
            for x, label in headings:
                page.insert_text((x, 185), label, fontsize=11)
            for t in trials:
                y = 193 + 32 * t["trial"]
                page.insert_text((38, y), str(t["trial"]), fontsize=11)
                page.insert_text((78, y), t["prompt"], fontsize=10)
                page.draw_line((328, y + 2), (440, y + 2), width=0.5)
                page.draw_line((459, y + 2), (548, y + 2), width=0.5)
            page.insert_text(
                (38, 674), "Record LEFT, RIGHT, TIMEOUT, INTERRUPTED or NOT_ATTEMPTED.", fontsize=10
            )
            page.insert_text(
                (38, 699),
                "Trial number and reason for each interruption or unattempted trial:",
                fontsize=10,
            )
            for y in (730, 758, 786):
                page.draw_line((38, y), (548, y), width=0.4)
        doc.save(folder / "facilitator-sheets.pdf", deflate=True)


def freeze(materials, designer, mode, participants, out):
    if not 1 <= participants <= 180 or (mode == "rehearsal") != (designer is None):
        raise ValueError("Use 1–180 slots. Only rehearsal uses two arms without a designer.")
    sources = read_json(materials / "sources.json")
    with new_folder(out) as folder:
        binding = None
        if (materials / "binding.json").exists() or (materials / "release.zip").exists():
            recorded = read_json(materials / "binding.json")
            shutil.copyfile(materials / "release.zip", folder / "release.zip")
            binding, _ = release_stimuli(folder / "release.zip", recorded["pair"][0]["target"])
            if binding != recorded or binding["sources"] != sources:
                raise ValueError("Study binding differs from release evidence")
            write_json(folder / "binding.json", binding)
        pair = binding["pair"] if binding else legacy_pair()
        names = (
            binding["sources"]
            if binding
            else ("original-7fr.pdf", "original-9fr.pdf", "variantsafe-9fr.pdf", "control-7fr.pdf")
        )
        for name in names:
            dest = folder / name
            shutil.copyfile(materials / name, dest)
            if bytes_hash(dest.read_bytes()) != sources[name]["pdf_hash"]:
                raise ValueError(f"Source proof changed: {name}")
        if designer:
            declaration = read_json(designer / "return.json")
            if (
                declaration.get("independent") is not True
                or declaration.get("saw_system_design_before_return") is not False
                or declaration.get("facilitator_content_reviewed") is not True
                or not all(
                    isinstance(declaration.get(k), str) and declaration[k].strip()
                    for k in ("role", "designer_code", "rationale")
                )
            ):
                raise ValueError("Complete the independent designer and content-review declaration")
            if binding and declaration.get("original_hashes") != {
                item["return_file"]: sources[item["original"]]["pdf_hash"] for item in pair
            }:
                raise ValueError("Designer return does not match the original proof hashes")
            for item in pair:
                path = designer / item["return_file"]
                dest = folder / item["designer"]
                shutil.copyfile(path, dest)
                geometry, barcode = inspect_pdf(dest)
                base_geometry, base_barcode = inspect_pdf(folder / item["original"])
                if (
                    max(abs(a - b) for a, b in zip(geometry, base_geometry, strict=True)) > 0.25
                    or barcode != base_barcode
                ):
                    raise ValueError(f"{path.name}: geometry or barcode differs from original")
            write_json(folder / "designer-return.json", declaration)
        allocations = {}
        prompts = []
        for slot in range(1, participants + 1):
            pid = f"{mode[0].upper()}{slot:03}"
            trials = schedule(slot, designer is not None, binding)
            allocations[pid] = trials
            booklet(folder, pid, trials)
            prompts.extend(
                {"participant": pid, "trial": t["trial"], "prompt": t["prompt"]} for t in trials
            )
        write_csv(folder / "facilitator-prompts.csv", ["participant", "trial", "prompt"], prompts)
        recording_forms(folder, allocations, mode)
        shutil.copyfile(materials / "PROTOCOL.md", folder / "PROTOCOL.md")
        shutil.copyfile(Path(__file__), folder / "selection_study.py")
        frozen = {
            "version": 1,
            "mode": mode,
            "time_limit_seconds": LIMIT,
            "allocations": allocations,
            "files": hashes(folder, (p.name for p in folder.iterdir())),
            "scorer_hash": bytes_hash(Path(__file__).read_bytes()),
        }
        if binding:
            frozen["version"] = 2
            frozen["release_sha256"] = binding["release_sha256"]
            frozen["protocol_sha256"] = frozen["files"]["PROTOCOL.md"]
            stimuli = dict(sources)
            if designer:
                for item in pair:
                    name = item["designer"]
                    stimuli[name] = {
                        "sku": item["target"],
                        "pdf_hash": frozen["files"][name],
                        "source": "independent designer return",
                    }
            frozen["stimuli"] = stimuli
        run = content_hash(frozen)
        write_json(folder / "freeze.json", {"run": run, **frozen})
        write_csv(
            folder / "participants.csv",
            P_FIELDS,
            ({"run": run, "participant": p} for p in allocations),
        )
        write_csv(
            folder / "first-picks.csv",
            T_FIELDS,
            (
                {"run": run, "participant": p, "trial": t["trial"]}
                for p, trials in allocations.items()
                for t in trials
            ),
        )


def validate_records(folder):
    frozen = read_json(folder / "freeze.json")
    run = frozen.pop("run")
    if (
        content_hash(frozen) != run
        or frozen["files"] != hashes(folder, frozen["files"])
        or frozen["scorer_hash"] != bytes_hash(Path(__file__).read_bytes())
    ):
        raise ValueError("Frozen inputs or scorer changed; use the original frozen version")
    allocation = frozen["allocations"]
    people = {}
    for row in read_csv(folder / "participants.csv", P_FIELDS):
        p, status = row["participant"], row["status"]
        if row["run"] != run or p not in allocation or p in people:
            raise ValueError("Duplicate or unexpected participant/run")
        if status:
            if (
                status not in ("COMPLETE", "STOPPED")
                or row["consent"] != "YES"
                or not row["role"].strip()
                or row["experience"] not in EXPERIENCE
                or row["prior_exposure"] not in ("YES", "NO")
                or (frozen["mode"] == "confirmation" and row["prior_exposure"] != "NO")
            ):
                raise ValueError(
                    f"{p}: check session status, consent, role, experience and prior exposure"
                )
        elif any(row[k] for k in P_FIELDS[3:]):
            raise ValueError(f"{p}: enter the session status")
        people[p] = row
    if set(people) != set(allocation):
        raise ValueError("Missing participant rows")
    expected = {(p, str(t["trial"])): t for p, ts in allocation.items() for t in ts}
    rows = []
    seen = set()
    for row in read_csv(folder / "first-picks.csv", T_FIELDS):
        p, index = key = row["participant"], row["trial"]
        if row["run"] != run or key not in expected or key in seen:
            raise ValueError(f"Duplicate or unexpected trial: {key}")
        seen.add(key)
        outcome, sec, reason = (row[k].strip() for k in ("outcome", "seconds", "reason"))
        if not people[p]["status"]:
            if outcome or sec or reason:
                raise ValueError(f"{key}: response without a recorded session")
            continue
        if outcome not in ("LEFT", "RIGHT", "TIMEOUT", "INTERRUPTED", "NOT_ATTEMPTED"):
            raise ValueError(f"{key}: record a first pick or an incomplete-trial code")
        seconds = float(sec) if sec else None
        picked = outcome in ("LEFT", "RIGHT")
        if (
            (picked and (seconds is None or not math.isfinite(seconds) or not 0 < seconds <= LIMIT))
            or (outcome == "TIMEOUT" and seconds != LIMIT)
            or (outcome in ("INTERRUPTED", "NOT_ATTEMPTED") and (not reason or seconds is not None))
            or (outcome == "NOT_ATTEMPTED" and people[p]["status"] == "COMPLETE")
        ):
            raise ValueError(f"{p} trial {index}: invalid timing, status or incomplete reason")
        t = expected[key]
        rows.append(
            dict(
                participant=p,
                trial=t["trial"],
                condition=t["condition"],
                outcome=outcome,
                seconds=seconds,
                wrong=(outcome != t["correct"]) if picked else None,
                reason=reason,
            )
        )
    if seen != expected.keys():
        raise ValueError("Missing trial rows")
    return run, frozen["mode"], people, rows


def metrics(rows):
    picks = [r for r in rows if r["wrong"] is not None]
    wrong = sum(r["wrong"] for r in picks)
    return {
        "scheduled_for_enrolled": len(rows),
        "attempted": sum(r["outcome"] != "NOT_ATTEMPTED" for r in rows),
        "picks": len(picks),
        "wrong": wrong,
        "error_rate": wrong / len(picks) if picks else None,
        "median_seconds": median(r["seconds"] for r in picks) if picks else None,
        "incomplete": dict(Counter(r["outcome"] for r in rows if r["wrong"] is None)),
    }


def score(folder):
    run, mode, people, rows = validate_records(folder)
    enrolled = {p: r for p, r in people.items() if r["status"]}
    arms = ["original", "variantsafe"] + ([] if mode == "rehearsal" else ["designer"])
    per = {
        p: {
            arm: metrics([r for r in rows if r["participant"] == p and r["condition"] == arm])
            for arm in [*arms, "control"]
        }
        for p in enrolled
    }
    comparisons = {}
    for baseline in [a for a in arms if a != "variantsafe"]:
        diffs = [
            v["variantsafe"]["error_rate"] - v[baseline]["error_rate"]
            for v in per.values()
            if v["variantsafe"]["picks"] == v[baseline]["picks"] == 4
        ]
        ci = None
        if len(diffs) >= 2:
            rng = random.Random(42004)  # noqa: S311 - reproducible participant bootstrap
            samples = sorted(mean(rng.choices(diffs, k=len(diffs))) for _ in range(2000))
            ci = [samples[49], samples[1949]]
        comparisons[baseline] = {
            "paired_participants": len(diffs),
            "mean_error_rate_difference": mean(diffs) if diffs else None,
            "participant_bootstrap_95": ci,
        }
    result = {
        "run": run,
        "mode": mode,
        "planned_slots": len(people),
        "enrolled": len(enrolled),
        "status": "NO_OBSERVATIONS" if not rows else mode.upper(),
        "participants": enrolled,
        "per_participant": per,
        "paired_vs_baseline": comparisons,
        "conditions": {
            a: metrics([r for r in rows if r["condition"] == a]) for a in [*arms, "control"]
        },
        "incomplete_trials": [r for r in rows if r["wrong"] is None],
    }
    write_json(folder / "results.json", result)
    return result


def collection_kit(release, out, sibling, participants):
    # Build and score the blank rehearsal before publishing an organizer archive.
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        root = Path(tmp) / "kit"
        materials = root / "materials"
        prepare_release(release, materials, sibling)
        rehearsal = root / "rehearsal"
        freeze(materials, None, "rehearsal", participants, rehearsal)
        score(rehearsal)
        guide = (
            "# Release-bound study kit\n\n"
            "Give the independent designer only materials/designer-handoff.zip. "
            "Keep the original filenames when collecting their return.\n\n"
            "For a dry run, print rehearsal/R001.pdf on landscape A4 at 100%, measure the "
            "50 mm line, and use page 1 of rehearsal/facilitator-sheets.pdf. The rehearsal "
            "contains no participant observations.\n\n"
            "materials/binding.json identifies the decision, each family member, and every "
            "original and chosen proof in materials/release.zip. The rehearsal manifest pins "
            "the booklets, protocol and scoring code.\n\n"
            "For a three-condition pilot, extract this kit. From the repository root run "
            "the following command with the extracted materials and the returned designer folder. "
            "Choose a new run directory. Use fresh participants for confirmation.\n\n"
            "```powershell\n.\\.venv\\Scripts\\python.exe scripts/selection_study.py freeze "
            "--materials PATH_TO_MATERIALS --designer PATH_TO_RETURN --mode pilot "
            "--out PATH_TO_NEW_RUN\n```\n\n"
            "Enter observations in the run's CSVs. Use the project's Python to execute the "
            "run's frozen selection_study.py with score --run PATH_TO_RUN.\n"
        )
        (root / "START-HERE.md").write_text(guide, encoding="utf-8")
        temporary = Path(tmp) / "organizer.zip"
        with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as packet:
            for path in sorted(root.rglob("*")):
                if path.is_file():
                    packet.write(path, path.relative_to(root).as_posix())
        # Exclusive publication keeps existing or concurrent kits intact.
        if os.name == "nt":
            temporary.rename(out)  # Windows refuses an existing destination.
        else:
            os.link(temporary, out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    prep = sub.add_parser("prepare")
    source = prep.add_mutually_exclusive_group(required=True)
    source.add_argument("--release", type=Path, help="Completed Studio evidence ZIP")
    source.add_argument(
        "--legacy-demo", action="store_true", help="Reconstruct the historical synthetic example"
    )
    prep.add_argument("--sibling", help="Existing SKU to pair with the proposed SKU")
    prep.add_argument("--out", type=Path, required=True)
    kit = sub.add_parser(
        "kit", help="Create a release-bound organizer ZIP with blank rehearsal booklets"
    )
    kit.add_argument("--release", type=Path, required=True)
    kit.add_argument("--sibling", help="Existing SKU to pair with the proposed SKU")
    kit.add_argument("--participants", type=int, default=6)
    kit.add_argument("--out", type=Path, required=True)
    f = sub.add_parser("freeze")
    f.add_argument("--materials", type=Path, required=True)
    f.add_argument("--designer", type=Path)
    f.add_argument("--mode", choices=MODES, required=True)
    f.add_argument("--participants", type=int, default=6)
    f.add_argument("--out", type=Path, required=True)
    sub.add_parser("score").add_argument("--run", type=Path, required=True)
    args = parser.parse_args()
    if args.cmd == "prepare":
        if args.release:
            prepare_release(args.release, args.out, args.sibling)
        elif args.sibling:
            parser.error("--sibling requires --release")
        else:
            prepare(args.out)
    elif args.cmd == "kit":
        collection_kit(args.release, args.out, args.sibling, args.participants)
    elif args.cmd == "freeze":
        freeze(args.materials, args.designer, args.mode, args.participants, args.out)
    else:
        report = score(args.run)
        print(f"{report['mode']}: {report['enrolled']} recorded sessions; {report['status']}")


if __name__ == "__main__":
    main()
