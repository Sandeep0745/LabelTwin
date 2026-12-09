# ruff: noqa: E501  (booklet text and report tables)
"""Outside reader check: people outside the team look for mistakes on 12 labels, then the app does.

Usage:  uv run python scripts/outside_reader_test.py build   # makes the pack (until it is locked)
        uv run python scripts/outside_reader_test.py lock    # once: after looking at every page
        uv run python scripts/outside_reader_test.py score   # after the answer sheets came back

Folder docs/independent-test/ (its README.md explains the steps):
  send-to-testers/tester-pack.zip   a booklet (PDF) and an answer sheet (CSV)
  keep-private/                     answer key, the label files and LOCK.json (SHA-256 of them all)
  returned/                         the filled answer sheets, unchanged
  results/<time>/                   results.md and results.json, never overwritten

`build` draws each label from the same plan the app uses, with the mistake of the answer key already
in the data, so nothing in the artwork gives it away. It never runs the app's check. `score` refuses
to run before a sheet is back or if a locked file changed; then it puts every label through the same
check as Compliance Check, with the lot and expiry of the production record. No AI, no network.
"""

import argparse
import csv
import io
import json
import sys
import zipfile
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pymupdf
import yaml
from run_label_layout_live import make_checker

from labeltwin.authoring.render import LayoutBlocked, render_label
from labeltwin.authoring.slots import DEMO_PRODUCTION, Slot, SlotPlan
from labeltwin.authoring.symbols import drawable, symbol_size
from labeltwin.domain.gs1 import GS1Error, build_hri
from labeltwin.domain.hashing import sha256_hex
from labeltwin.rules.loader import load_dataset
from labeltwin.verification.layout_check import LayoutChecker
from labeltwin.verification.symbol_image import paint
from labeltwin.verification.upload_check import CHECKER_VERSION, check_upload

REPO = Path(__file__).resolve().parents[1]
HOME = REPO / "docs" / "independent-test"
MM = 72 / 25.4
OWN = ("M1", "M2")

NAMES = {
    "DEVICE_IDENTIFICATION": "Product line (top)",
    "MANUFACTURER_NAME": "Manufacturer",
    "MANUFACTURER_ADDRESS": "Manufacturer address",
    "AUTHORISED_REP_NAME": "EU representative",
    "AUTHORISED_REP_ADDRESS": "EU representative address",
    "STERILE_INDICATION": "Sterile",
    "SINGLE_USE_STATEMENT": "Single-use text",
    "DO_NOT_REUSE_SYMBOL": "Do-not-re-use symbol",
    "LOT_NUMBER": "Lot number",
    "USE_BY_DATE": "Use-by date",
    "CE_MARK": "CE mark",
    "CE_NOTIFIED_BODY_ID": "Number beside the CE mark",
    "MEDICAL_DEVICE_INDICATION": "Medical device symbol",
    "RX_STATEMENT": "Prescription text",
    "MR_UNSAFE_SYMBOL": "MR safety symbol",
    "UDI_DI": "Numbers beside the barcode",
}


class TestError(ValueError):
    __test__ = False  # not a pytest class


@dataclass(frozen=True)
class Home:
    root: Path = HOME

    @property
    def key(self) -> Path:
        return self.root / "keep-private" / "answer-key.yaml"

    @property
    def labels(self) -> Path:
        return self.root / "keep-private" / "labels"

    @property
    def lock(self) -> Path:
        return self.root / "keep-private" / "LOCK.json"

    @property
    def pack(self) -> Path:
        return self.root / "send-to-testers" / "tester-pack.zip"

    @property
    def returned(self) -> Path:
        return self.root / "returned"

    def cases(self) -> list[dict[str, Any]]:
        return list(yaml.safe_load(self.key.read_text(encoding="utf-8"))["labels"])


# ---- labels with a mistake in their data ----


def spoil(plan: SlotPlan, mistake: Mapping[str, Any] | None) -> SlotPlan:
    """The plan with one item printed wrongly, or the same plan for a correct label."""
    if mistake is None:
        return plan
    old = next((s for s in plan.slots if s.element_key == mistake["item"]), None)
    if old is None:
        raise TestError(f"{mistake['item']} is not on this label")
    new: Slot | None
    if mistake.get("remove"):
        new = None
    elif "gtin" in mistake:
        if old.gs1 is None:
            raise TestError(f"{old.element_key} is not the barcode")
        gs1 = {**old.gs1, "01": str(mistake["gtin"])}
        try:
            new = replace(old, gs1=gs1, text=build_hri(list(gs1.items())))
        except GS1Error as exc:
            raise TestError(f"not a valid product number: {exc}") from exc
    elif "symbol" in mistake:
        if old.symbol_key is None or mistake["symbol"] not in drawable():
            raise TestError(f"cannot print the symbol {mistake['symbol']!r} there")
        new = replace(old, symbol_key=str(mistake["symbol"]))
    else:
        if old.gs1 is not None or not old.text:
            raise TestError(f"{old.element_key} has no text to replace")
        new = replace(old, text=str(mistake["text"]))
    if new == old:
        raise TestError("that is what the correct label prints")
    slots = tuple(new if s is old else s for s in plan.slots if s is not old or new is not None)
    return replace(plan, slots=tuple(s for s in slots if s is not None))


def draw(checker: LayoutChecker, mistake: Mapping[str, Any] | None) -> bytes:
    try:
        return render_label(spoil(checker.plan, mistake), checker.template).pdf
    except LayoutBlocked as exc:
        raise TestError(f"the label does not fit: {exc}") from exc


# ---- booklet and answer sheet ----

INTRO = [
    ("h", "Find the mistakes: label reading test"),
    ("p", "Thank you for helping. You will look at 12 labels of an invented medical product. Some are "
     "correct. Others have a mistake. Your job is to find out which. You need no medical knowledge "
     "and you install nothing. It takes about 20 to 30 minutes."),
    ("h2", "What to do"),
    ("p", "1. Open answers.csv in Excel, Google Sheets or any spreadsheet program. If you cannot, write "
     "your answers on paper or in a message instead."),
    ("p", "2. Fill in the first four rows about you. A nickname is fine. Note the time you start."),
    ("p", "3. Each label has its own page. At the top is the label. Below it is a list of what the label "
     "must show. Compare them item by item: letters, numbers and pictures. Something may also be "
     "missing."),
    ("p", "4. In your_answer write OK or WRONG. If it is WRONG, also write the number of the item from "
     "the list and, in a few words, what is wrong."),
    ("p", "5. At the end, make up two mistakes of your own (last page). Then save the file and send it "
     "back."),
    ("h2", "Please"),
    ("p", "- Work alone and do not use the LabelTwin / VariantSafe app or an AI tool."),
    ("p", "- Do not ask the project team which labels are wrong. If you are not sure, choose what you "
     "think is more likely. Not finding a mistake is a useful result too."),
    ("p", "- You do not need to scan the barcode square. Compare the numbers printed beside it."),
    ("p", "- Position, size and line breaks do not matter. The small line at the bottom of each label "
     "('Prototype ...') is not part of the test. German and French texts only need to match the list."),
    ("h2", "What happens with your answers"),
    ("p", "They are counted and shown next to the app's results in a student project. Only your nickname, "
     "your field of study or work, and your answers are used. Everything on the labels is invented."),
]  # fmt: skip

OWN_TEXT = [
    ("h", "Your own two mistakes (rows M1 and M2)"),
    ("p", "Now you set the test. Think of two mistakes that could really happen on a label and that you "
     "believe a computer check might miss. For each one choose one of the 12 labels, and imagine its "
     "correct version."),
    ("p", "- your_answer: the label, for example L05"),
    ("p", "- item_number: the item from that label's list"),
    ("p", "- what_is_wrong: the word PRINT: and then exactly what should be printed instead, for example "
     "PRINT: 2 Example Road. Or only the word REMOVE if the item should be missing."),
    ("p", "- If the item is only a picture, write PRINT: and the name of one picture below. For the numbers "
     "beside the barcode, write PRINT: and the 14 digits that should follow (01)."),
    ("p", "Please do not repeat a mistake you found in the test."),
    ("h2", "Names of the pictures"),
]  # fmt: skip


def _write(page: pymupdf.Page, y: float, kind: str, text: str) -> float:
    size = {"h": 18.0, "h2": 12.5, "p": 10.5}[kind]
    font = "helv" if kind == "p" else "hebo"
    y += {"h": 0, "h2": 8, "p": 0}[kind]
    box = pymupdf.Rect(50, y, 545, 800)
    left = page.insert_textbox(box, text, fontsize=size, fontname=font, lineheight=1.35)
    if left < 0:
        raise TestError("the booklet text does not fit on the page")
    return float(800 - left + 5)


def _label_page(doc: pymupdf.Document, number: str, checker: LayoutChecker, pdf: bytes) -> None:
    page = doc.new_page(width=595, height=842)
    page.insert_text((50, 50), f"Label {number}", fontsize=18, fontname="hebo")
    with pymupdf.open(stream=pdf, filetype="pdf") as label:
        r = label[0].rect
        scale = min(495 / r.width, 330 / r.height)
        box = pymupdf.Rect(50, 64, 50 + r.width * scale, 64 + r.height * scale)
        page.show_pdf_page(box, label, 0)
    y = box.y1 + 26
    page.insert_text((50, y), "The label must show:", fontsize=12.5, fontname="hebo")
    y += 10
    for i, s in enumerate(checker.plan.slots, 1):
        page.draw_line((50, y), (545, y), color=(0.8, 0.8, 0.8), width=0.5)
        mid = y + 15
        page.insert_text((54, mid), str(i), fontsize=10.5, fontname="hebo")
        name = NAMES.get(s.element_key, s.element_key)
        page.insert_text((76, mid), name, fontsize=9.5, fontname="helv")
        x = 222.0
        if s.symbol_key:
            w, h = symbol_size(s.symbol_key)
            k = 17 / h
            paint(page, s.symbol_key, (x, y + 3, x + w * k, y + 20))
            x += w * k + 8
        text = s.text.replace("(17)", "  (17)").replace("(10)", "  (10)")
        if s.text:
            page.insert_text((x, mid), text, fontsize=9, fontname="helv")
        elif s.symbol_key:
            page.insert_text((x, mid), "(picture only)", fontsize=9, fontname="heit")
        y += 23
    page.draw_line((50, y), (545, y), color=(0.8, 0.8, 0.8), width=0.5)
    foot = f"Answer sheet, row {number}: OK or WRONG, item number, what is wrong"
    page.insert_text((50, 815), foot, fontsize=9, fontname="heit")


def booklet(labels: list[tuple[str, LayoutChecker, bytes]]) -> bytes:
    with pymupdf.open() as doc:
        page, y = doc.new_page(width=595, height=842), 45.0
        for kind, text in INTRO:
            y = _write(page, y, kind, text)
        for number, checker, pdf in labels:
            _label_page(doc, number, checker, pdf)
        page, y = doc.new_page(width=595, height=842), 45.0
        for kind, text in OWN_TEXT:
            y = _write(page, y, kind, text)
        for i, key in enumerate(sorted(drawable())):
            x, top = 54 + 250 * (i % 2), y + 10 + 32 * (i // 2)
            w, h = symbol_size(key)
            paint(page, key, (x, top, x + w * 22 / h, top + 22))
            page.insert_text((x + 102, top + 15), key, fontsize=10, fontname="helv")
        doc.set_metadata({"title": "Label reading test"})
        return bytes(doc.tobytes(garbage=4, deflate=True, no_new_id=True))


FIELDS = ["row", "question", "your_answer", "item_number", "what_is_wrong"]


def answer_sheet(numbers: list[str]) -> bytes:
    rows = [
        ("Q1", "Your name or a nickname"),
        ("Q2", "Your field of study or work"),
        ("Q3", "Did you work on this project or see its answers? (yes / no)"),
        ("Q4", "How many minutes did the 12 labels take?"),
        *((n, f"Label {n}: OK or WRONG?") for n in numbers),
        *((m, "Your own mistake: which label?") for m in OWN),
    ]
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(FIELDS)
    w.writerows([*r, "", "", ""] for r in rows)
    return buf.getvalue().encode("utf-8-sig")


def _zip(files: Mapping[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 8, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, data)
    return buf.getvalue()


# ---- build and lock ----


def _sha(data: bytes) -> str:
    return "sha256:" + sha256_hex(data)


def app_hash() -> str:
    """One hash over the app's checking code, rules and product data (line endings ignored)."""
    files = sorted((REPO / "packages" / "labeltwin").rglob("*.py"))
    for folder in ("curated_rules", "synthetic_products", "approved_demo_phrases", "templates"):
        files += sorted((REPO / "data" / folder).rglob("*.yaml"))
    parts = [
        f"{f.relative_to(REPO).as_posix()} {_sha(f.read_bytes().replace(b'\r\n', b'\n'))}"
        for f in files
    ]
    return _sha("\n".join(parts).encode())


def build(home: Home) -> dict[str, Any]:
    if home.lock.exists():
        raise TestError("the pack is already locked: it is never rebuilt")
    made = []
    for case in home.cases():
        checker = make_checker(case["variant"])
        made.append((case["id"], checker, draw(checker, case["mistake"])))
    home.labels.mkdir(parents=True, exist_ok=True)
    home.pack.parent.mkdir(parents=True, exist_ok=True)
    for number, _, pdf in made:
        (home.labels / f"{number}.pdf").write_bytes(pdf)
    sheet = answer_sheet([n for n, _, _ in made])
    home.pack.write_bytes(_zip({"labels-booklet.pdf": booklet(made), "answers.csv": sheet}))
    return {"labels": len(made), "pack": str(home.pack)}


def _locked_files(home: Home) -> dict[str, str]:
    files = [home.key, home.pack, *sorted(home.labels.glob("*.pdf"))]
    return {f.relative_to(home.root).as_posix(): _sha(f.read_bytes()) for f in files}


def lock(home: Home) -> None:
    if home.lock.exists():
        raise TestError("already locked")
    body = {
        "locked_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "note": "Locked before the app's check was run on any of these labels.",
        "app_hash": app_hash(),
        "checker_version": CHECKER_VERSION,
        "files": _locked_files(home),
    }
    home.lock.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8", newline="\n")


# ---- score ----


def read_sheet(path: Path) -> dict[str, dict[str, str]]:
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")  # what Excel on Windows writes for a plain CSV
    delimiter = max(",;\t", key=text.split("\n", 1)[0].count)
    rows = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    if not rows.fieldnames or not set(FIELDS) <= set(rows.fieldnames):
        raise TestError(f"{path.name}: the first line must be {', '.join(FIELDS)}")
    return {r["row"].strip(): {k: (r[k] or "").strip() for k in FIELDS} for r in rows if r["row"]}


def _items(text: str, plan: SlotPlan) -> set[str]:
    numbers = "".join(c if c.isdigit() else " " for c in text).split()
    return {plan.slots[int(n) - 1].element_key for n in numbers if 0 < int(n) <= len(plan.slots)}


def app_check(checker: LayoutChecker, pdf: bytes) -> dict[str, Any]:
    ds = load_dataset()
    report = check_upload(
        pdf,
        checker.plan,
        checker.compiled,
        checker.facts,
        lot=DEMO_PRODUCTION.lot,
        expiry=DEMO_PRODUCTION.expiry(int(checker.facts["shelf_life_months"])),
        known_symbols=checker.known_symbols,
        library=ds.library,
    )
    bad = [f for f in report.findings if f.severity in {"blocking", "review"}]
    said = {"BLOCKED": "WRONG", "REVIEW_REQUIRED": "REVIEW"}.get(report.verdict, "OK")
    return {
        "says": said,
        "items": sorted({f.element_key for f in bad if f.element_key}),
        "findings": [f"{f.check_id} {f.element_key or ''}".strip() for f in bad],
    }


def _own(row: Mapping[str, str], checkers: Mapping[str, LayoutChecker]) -> dict[str, Any]:
    """A tester's own mistake, put on the correct label and checked by the app."""
    number = row["your_answer"].upper()
    out: dict[str, Any] = {"label": number, "wanted": row["what_is_wrong"]}
    try:
        if number not in checkers:
            raise TestError("no such label")
        checker = checkers[number]
        keys = _items(row["item_number"], checker.plan)
        if len(keys) != 1:
            raise TestError("needs exactly one item number from that label")
        item = keys.pop()
        slot = next(s for s in checker.plan.slots if s.element_key == item)
        text = row["what_is_wrong"]
        if text.upper().startswith("PRINT:"):  # keeps Excel from changing numbers and dates
            text = text[6:].strip()
        mistake: dict[str, Any] = {"item": item}
        if not text:
            raise TestError("does not say what to print")
        if text.upper() == "REMOVE":
            mistake["remove"] = True
        elif slot.gs1 is not None:
            mistake["gtin"] = text.removeprefix("(01)").strip()
        elif slot.symbol_key and (not slot.text or text.upper() in drawable()):
            mistake["symbol"] = text.upper()
        else:
            mistake["text"] = text
        out |= {"item": item, "app": app_check(checker, draw(checker, mistake))}
    except TestError as exc:
        out["not_usable"] = str(exc)
    return out


def _count(cases: list[dict[str, Any]], says: Mapping[str, tuple[str, set[str]]]) -> dict[str, int]:
    """says: label -> (OK | WRONG | REVIEW | '', items named)."""
    wrong = [c for c in cases if c["mistake"]]
    right = [c for c in cases if not c["mistake"]]
    return {
        "mistakes": len(wrong),
        "found": sum(says[c["id"]][0] == "WRONG" for c in wrong),
        "right_item": sum(
            says[c["id"]][0] == "WRONG" and c["mistake"]["item"] in says[c["id"]][1] for c in wrong
        ),
        "correct_labels": len(right),
        "false_alarms": sum(says[c["id"]][0] == "WRONG" for c in right),
        "sent_to_review": sum(v[0] == "REVIEW" for v in says.values()),
        "no_answer": sum(v[0] == "" for v in says.values()),
    }


def score(home: Home) -> Path:
    if not home.lock.exists():
        raise TestError("build and lock the pack first")
    locked = json.loads(home.lock.read_text(encoding="utf-8"))
    if _locked_files(home) != locked["files"]:
        raise TestError("a locked file changed, was added or is missing: the test cannot be scored")
    sheets = sorted(home.returned.glob("*.csv"))
    if not sheets:
        raise TestError("no answer sheet in returned/ yet (save each one there as .csv)")
    read = {p.name: read_sheet(p) for p in sheets}
    cases = home.cases()
    checkers = {c["id"]: make_checker(c["variant"]) for c in cases}
    app = {
        n: app_check(checker, (home.labels / f"{n}.pdf").read_bytes())
        for n, checker in checkers.items()
    }
    testers = []
    for name, rows in read.items():
        says = {}
        for n, checker in checkers.items():
            row = rows.get(n, dict.fromkeys(FIELDS, ""))
            answer = row["your_answer"].upper()
            says[n] = (
                answer if answer in {"OK", "WRONG"} else "",
                _items(row["item_number"], checker.plan),
            )
        about = {q: rows.get(q, {}).get("your_answer", "") for q in ("Q1", "Q2", "Q3", "Q4")}
        testers.append(
            {
                "sheet": name,
                "sheet_sha256": _sha((home.returned / name).read_bytes()),
                "who": about["Q1"],
                "field": about["Q2"],
                "outside": about["Q3"].lower() in {"no", "n"},
                "minutes": about["Q4"],
                "answers": {n: {"says": s, "items": sorted(i)} for n, (s, i) in says.items()},
                "counts": _count(cases, says),
                "own": [_own(rows[m], checkers) for m in OWN if rows.get(m, {}).get("your_answer")],
            }
        )
    body = {
        "scored_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "locked_at": locked["locked_at"],
        "app_changed_since_lock": app_hash() != locked["app_hash"],
        "checker_version": CHECKER_VERSION,
        "app": app,
        "app_counts": _count(cases, {n: (a["says"], set(a["items"])) for n, a in app.items()}),
        "testers": testers,
    }
    out = home.root / "results" / f"{datetime.now(UTC):%Y%m%d-%H%M%S}"
    out.mkdir(parents=True, exist_ok=False)
    text = json.dumps(body, ensure_ascii=False, indent=2) + "\n"
    (out / "results.json").write_text(text, encoding="utf-8", newline="\n")
    (out / "results.md").write_text(report(cases, body), encoding="utf-8", newline="\n")
    return out


def _cell(text: object) -> str:
    return " ".join(str(text).replace("|", "/").split())


def report(cases: list[dict[str, Any]], body: Mapping[str, Any]) -> str:
    def line(who: str, c: Mapping[str, int]) -> str:
        return (
            f"| {who} | {c['found']}/{c['mistakes']} | {c['right_item']}/{c['mistakes']} | "
            f"{c['false_alarms']}/{c['correct_labels']} | {c['sent_to_review']} | {c['no_answer']} |"
        )

    testers = body["testers"]
    changed = "**YES: say so when you quote this**" if body["app_changed_since_lock"] else "no"
    md = [
        "# Outside reader check: results",
        "",
        "**This is not an independent test of the app.** An AI assistant that helped to build the app "
        "chose the 12 labels and their mistakes. Independent are only the readers marked 'outside' and "
        "the mistakes they made up. Small numbers: raw counts, no percentages.",
        "",
        f"Locked {body['locked_at']}, scored {body['scored_at']}. App changed since the lock: {changed}.",
        "",
        "| Who | Mistakes found | Right item named | Correct labels called wrong | Sent to review | No answer |",
        "|---|---|---|---|---|---|",
        line("App", body["app_counts"]),
    ]
    for i, t in enumerate(testers, 1):
        place = "outside" if t["outside"] else "NOT outside, or did not say"
        about = (
            f"Reader {i} ({place}; {_cell(t['field']) or '?'}; {_cell(t['minutes']) or '?'} min)"
        )
        md.append(line(about, t["counts"]))
    md += ["", "## Label by label", ""]
    md += [
        "| Label | Truth | App | "
        + " | ".join(f"Reader {i + 1}" for i in range(len(testers)))
        + " |"
    ]
    md += ["|---|---|---|" + "---|" * len(testers)]
    for c in cases:
        a = body["app"][c["id"]]
        cells = [f"{a['says']} ({_cell(', '.join(a['findings']))})" if a["findings"] else a["says"]]
        for t in testers:
            r = t["answers"][c["id"]]
            cells.append(f"{r['says'] or 'no answer'} {', '.join(r['items'])}".strip())
        md.append(f"| {c['id']} | {_cell(c['why'])} | " + " | ".join(cells) + " |")
    md += ["", "## Mistakes made up by the readers", ""]
    own = [(i, o) for i, t in enumerate(testers, 1) for o in t["own"]]
    if not own:
        md.append("None.")
    else:
        md += ["| Reader | Label | Item | Printed instead | App |", "|---|---|---|---|---|"]
    for i, o in own:
        result = o["app"]["says"] if "app" in o else f"not usable: {o['not_usable']}"
        item = o.get("item", "?")
        md.append(
            f"| {i} | {_cell(o['label'])} | {item} | {_cell(o['wanted'])} | {_cell(result)} |"
        )
    return "\n".join(md) + "\n"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["build", "lock", "score"])
    args = ap.parse_args()
    home = Home()
    try:
        if args.command == "build":
            print(build(home), "- look at every page, then run: lock")
        elif args.command == "lock":
            lock(home)
            print("locked:", home.lock)
        else:
            print("written:", score(home))
    except TestError as exc:
        print(f"cannot {args.command}: {exc}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
