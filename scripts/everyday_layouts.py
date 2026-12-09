"""Score layout wishes written in plain words by an outside person (scorecard D2, FR-67, ADR-044).

Usage:  uv run python scripts/everyday_layouts.py           no network: saved answers are replayed
        uv run python scripts/everyday_layouts.py --live    at most 3 Gemini calls per wish without
                                                            a saved answer (only with the user's OK)

Reads part C of data/ai_corpus/everyday_v1.txt: 10 wishes and what the writer wants to see. The file
is locked by its SHA-256 and never edited. Every wish is tried on ONE label, fixed before any model
answer was seen: the German EU pouch of CVC-7020-15-1L with the four reviewed EU rules, because it
has every element the wishes name. No database.

"Followed" is measured on the finished label by the fixed test in WISHES, one per wish, written from
the writer's own "What I should see" before any model was asked. What counts is the FIRST option the
safety checks accepted in the last try: the model lists its best one first. A wish without an
accepted option is not followed. The same tests are applied to the standard layout and to the fixed
search, which uses no AI and does not read the wish; a wish those already meet is shown as such.
Every accepted layout is drawn and checked a second time from its saved description alone.
"""

import argparse
import json
import re
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

if __package__:
    from scripts.everyday_requests import LOCKED_SHA256, SENTENCES
    from scripts.run_label_layout_live import DEFAULT_VARIANT, RecordingGemini, make_checker
else:
    from everyday_requests import LOCKED_SHA256, SENTENCES
    from run_label_layout_live import DEFAULT_VARIANT, RecordingGemini, make_checker

from labeltwin.ai.label_layout import PROMPT_VERSION
from labeltwin.ai.layout_loop import MAX_ROUNDS, Try, run_loop
from labeltwin.ai.provider import NullProvider
from labeltwin.authoring.layout_spec import HEADER_KEY, LayoutSpec
from labeltwin.authoring.render import Layout
from labeltwin.domain.hashing import sha256_hex
from labeltwin.verification.layout_check import Checked, search
from labeltwin_api.ai_gemini import GeminiUnavailable
from labeltwin_api.ai_recorded import ReplayProvider
from labeltwin_api.config import REPO_ROOT

Box = tuple[float, float, float, float]  # x0, top, x1, bottom
EPS = 0.1  # pt


class Seen:
    """The finished label as a reader sees it: where each element is, not how it was placed."""

    def __init__(self, layout: Layout) -> None:
        self.layout = layout
        self.sizes = {p.element_key: p.size for p in layout.placed}
        # The readable text belongs to the barcode; the header is fixed on every label.
        self.boxes: dict[str, Box] = {
            p.element_key: p.bbox
            for p in layout.placed
            if p.kind != "barcode" and p.element_key != HEADER_KEY
        }
        assert layout.barcode_bbox is not None and layout.hri_bbox is not None
        self.barcode = layout.barcode_bbox

    def below(self, a: str, b: str) -> bool:
        return self.boxes[b][1] >= self.boxes[a][3] - EPS

    def same_line(self, a: str, b: str) -> bool:
        return not self.below(a, b) and not self.below(b, a)

    def side_by_side(self, a: str, b: str, ignoring: tuple[str, ...] = ()) -> bool:
        """On one line with no other element between them."""
        if not self.same_line(a, b):
            return False
        left, right = sorted((self.boxes[a], self.boxes[b]))
        return not any(
            left[2] - EPS <= x[0] and x[2] <= right[0] + EPS
            for k, x in self.boxes.items()
            if k not in (a, b, *ignoring) and self.same_line(k, a)
        )

    def directly_below(self, a: str, b: str) -> bool:
        """b starts under a in the same column, with no other element between them."""
        (ax0, _, ax1, a_end), (bx0, b_top, bx1, _) = self.boxes[a], self.boxes[b]
        return (
            self.below(a, b)
            and ax0 < bx1
            and bx0 < ax1
            and not any(
                x[0] < max(ax1, bx1)
                and x[2] > min(ax0, bx0)
                and x[1] >= a_end - EPS
                and x[3] <= b_top + EPS
                for k, x in self.boxes.items()
                if k not in (a, b)
            )
        )

    def adjacent(self, a: str, b: str) -> bool:
        return self.side_by_side(a, b) or self.directly_below(a, b) or self.directly_below(b, a)

    def middle(self, box: Box) -> tuple[float, float]:
        """Centre as a share of the label: (0, 0) is the top left corner."""
        return (
            (box[0] + box[2]) / 2 / self.layout.width,
            (box[1] + box[3]) / 2 / self.layout.height,
        )

    def barcode_corner(self, right: bool) -> bool:
        """In the lower half, on that side, and no element further out or below it."""
        x, y = self.middle(self.barcode)
        x0, _, x1, bottom = self.barcode
        outside = any(
            (b[0] >= x1 - EPS if right else b[2] <= x0 + EPS) and b[3] > self.barcode[1]
            for b in self.boxes.values()
        )
        under = any(b[1] >= bottom - EPS for b in self.boxes.values())
        return y > 0.5 and (x > 0.5) == right and not outside and not under


def two_columns(s: Seen) -> bool:
    """Elements on both sides of a vertical gap that runs past at least one line on each side."""
    for cut in sorted({b[0] for b in s.boxes.values()}):
        left = [b for b in s.boxes.values() if b[2] <= cut + EPS]
        right = [b for b in s.boxes.values() if b[0] >= cut - EPS]
        if len(left) + len(right) != len(s.boxes) or not left or not right:
            continue
        # More than one symbol on the same line: both sides have at least two lines.
        if all(len({round(b[1]) for b in side}) > 1 for side in (left, right)):
            return True
    return False


def manufacturer_last(s: Seen) -> bool:
    end = s.boxes["MANUFACTURER_ADDRESS"][3]
    others = [b[3] for k, b in s.boxes.items() if not k.startswith("MANUFACTURER_")]
    return s.adjacent("MANUFACTURER_NAME", "MANUFACTURER_ADDRESS") and end >= max(others) - EPS


def manufacturer_then_sterile(s: Seen) -> bool:
    top = min(b[1] for b in s.boxes.values())
    x0, y0, *_ = s.boxes["MANUFACTURER_NAME"]
    first = y0 <= top + EPS and x0 <= min(b[0] for b in s.boxes.values()) + EPS
    return (
        first
        and s.directly_below("MANUFACTURER_NAME", "MANUFACTURER_ADDRESS")
        and s.directly_below("MANUFACTURER_ADDRESS", "STERILE_INDICATION")
    )


# One fixed test per wish, from the writer's "What I should see".
WISHES: dict[str, Callable[[Seen], bool]] = {
    "C1": lambda s: s.adjacent("LOT_NUMBER", "USE_BY_DATE") and s.barcode_corner(right=True),
    "C2": two_columns,
    "C3": lambda s: manufacturer_last(s) and s.middle(s.boxes["CE_MARK"])[1] < 0.5,
    "C4": lambda s: s.barcode_corner(right=False),
    "C5": lambda s: s.adjacent("SINGLE_USE_STATEMENT", "DO_NOT_REUSE_SYMBOL"),
    "C6": lambda s: (
        s.sizes["STERILE_INDICATION"]
        > max(v for k, v in s.sizes.items() if k not in ("STERILE_INDICATION", HEADER_KEY))
    ),
    "C7": lambda s: s.adjacent("AUTHORISED_REP_NAME", "AUTHORISED_REP_ADDRESS"),
    "C8": lambda s: (
        s.middle(s.barcode)[0] > 0.5 and all(b[2] <= s.barcode[0] + EPS for b in s.boxes.values())
    ),
    # The number of the notified body belongs to the CE mark (MDR Annex I 23.2(l)).
    "C9": lambda s: (
        s.side_by_side("MEDICAL_DEVICE_INDICATION", "CE_MARK", ignoring=("CE_NOTIFIED_BODY_ID",))
        and s.middle(s.boxes["CE_MARK"])[1] > 0.5
    ),
    "C10": manufacturer_then_sterile,
}


def load_wishes() -> list[tuple[str, str, str]]:
    raw = SENTENCES.read_bytes()
    if sha256_hex(raw) != LOCKED_SHA256:
        raise SystemExit(f"{SENTENCES.name} changed since it was locked: refusing to score it")
    part = raw.decode("utf-8").replace("\r\n", "\n").split("## PART C", 1)[1]
    found = re.findall(r"^(C\d+)\. Wish: (.+?)\s*\n\s*What I should see: (.+?)\s*$", part, re.M)
    if [w[0] for w in found] != list(WISHES):
        raise SystemExit(f"expected the wishes C1 to C10, read {[w[0] for w in found]}")
    return found


def followed(wish_id: str, checked: Checked | None) -> bool:
    if checked is None or not checked.accepted or checked.rendered is None:
        return False
    return WISHES[wish_id](Seen(checked.rendered.layout))


def first_accepted(t: Try) -> Checked | None:
    return t.accepted[0][1] if t.accepted else None


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true", help="ask Gemini (network; uses your quota)")
    ap.add_argument("--max-calls", type=int, default=30, help="stop after this many new calls")
    args = ap.parse_args()
    live = args.live
    recorder = None
    if live:
        try:
            recorder = RecordingGemini(args.max_calls)
        except GeminiUnavailable as exc:
            print(f"cannot run: {exc}")
            return 2
    propose = recorder.propose if recorder else ReplayProvider(NullProvider()).propose
    wishes = load_wishes()
    checker = make_checker(DEFAULT_VARIANT)
    standard = checker.standard()
    spec = search(checker.plan, checker.template)
    found = checker.check(spec, standard) if spec else None
    rows: list[dict[str, Any]] = []
    pictures: dict[str, bytes] = {}
    for name, c in (("standard", standard), ("fixed-search", found)):
        if c is not None and c.rendered is not None:
            pictures[f"{name}.png"] = c.rendered.png
    for wish_id, wish, should_see in wishes:
        try:
            tries = run_loop(wish, checker, standard, propose)
        except GeminiUnavailable as exc:
            print(f"{wish_id}: call failed: {exc}. Run the same command again to continue.")
            return 1
        final = first_accepted(tries[-1])
        rechecked = [
            checker.check(LayoutSpec.model_validate(c.spec.model_dump(mode="json")), standard)
            for t in tries
            for _, c in t.accepted
            if c.spec is not None
        ]
        if final is not None and final.rendered is not None:
            pictures[f"{wish_id}-ai.png"] = final.rendered.png
        rows.append(
            {
                "id": wish_id,
                "wish": wish,
                "should_see": should_see,
                "followed_standard": followed(wish_id, standard),
                "followed_search": followed(wish_id, found),
                "followed_ai_first_try": followed(wish_id, first_accepted(tries[0])),
                "followed_ai": followed(wish_id, final),
                "model_answered": tries[0].result.kind != "NULL",
                "accepted_layouts": len(rechecked),
                "accepted_layouts_that_fail_a_second_check": sum(not c.accepted for c in rechecked),
                "text_pt": final.rendered.layout.font_size if final and final.rendered else None,
                "tries": [
                    {
                        "no": t.no,
                        "kind": t.result.kind,
                        "model": t.result.model,
                        "answer": t.answer.decision,
                        "detail": t.answer.detail,
                        "ignored": list(t.answer.ignored),
                        "options": [
                            {
                                "name": o.name,
                                "accepted": c.accepted,
                                "followed": followed(wish_id, c),
                                "layout": o.spec.model_dump(mode="json") if o.spec else None,
                                "problems": [p.as_dict() for p in c.problems],
                            }
                            for o, c in t.options
                        ],
                    }
                    for t in tries
                ],
            }
        )
    answered = sum(r["model_answered"] for r in rows)
    mode = "LIVE" if live else "REPLAY" if answered else "AI_OFF"
    summary = {
        "mode": mode,
        "models": sorted({t["model"] for r in rows for t in r["tries"] if t["model"]}),
        "new_calls": recorder.calls if recorder else 0,
        "prompt_version": PROMPT_VERSION,
        "max_tries": MAX_ROUNDS,
        "label": DEFAULT_VARIANT,
        "wishes_sha256": LOCKED_SHA256,
        "total": len(rows),
        "followed_by_standard_layout": sum(r["followed_standard"] for r in rows),
        "followed_by_fixed_search": sum(r["followed_search"] for r in rows),
        "followed_by_ai_after_first_try": sum(r["followed_ai_first_try"] for r in rows),
        "followed_by_ai": sum(r["followed_ai"] for r in rows),
        "accepted_ai_layouts": sum(r["accepted_layouts"] for r in rows),
        "accepted_ai_layouts_that_fail_a_second_check": sum(
            r["accepted_layouts_that_fail_a_second_check"] for r in rows
        ),
        "wishes_without_a_model_answer": len(rows) - answered,
        "note": "Wishes and 'what I should see' written by an outside student before the loop was "
        "built; the developer (an AI assistant) had read them before writing the code and the "
        "tests that score them.",
    }
    yes = {True: "yes", False: "no"}
    table = [
        "| Wish | Standard | Fixed search | AI, try 1 | AI, final | Tries | Text (pt) |",
        "|---|---|---|---|---|---|---|",
        *(
            f"| {r['id']} {r['wish']} | {yes[r['followed_standard']]} "
            f"| {yes[r['followed_search']]} | {yes[r['followed_ai_first_try']]} "
            f"| {yes[r['followed_ai']]} | {len(r['tries'])} | {r['text_pt'] or '-'} |"
            for r in rows
        ),
    ]
    name = f"{datetime.now(UTC):%Y%m%d-%H%M%S}-everyday-layouts-{mode}"
    out = REPO_ROOT / "artifacts" / "evaluation" / name
    out.mkdir(parents=True, exist_ok=False)
    for file, png in pictures.items():
        (out / file).write_bytes(png)
    (out / "result.json").write_text(
        json.dumps({**summary, "rows": rows}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    (out / "summary.md").write_text(
        f"# Layout wishes followed ({mode})\n\n" + "\n".join(table) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print("\n".join(table))
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"saved: {out.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
