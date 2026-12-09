"""Live label scanner: one camera frame against the artwork of one label revision (feature 9, AR).

Nothing is stored and nothing is decided here: the recorded check stays the line check (ADR-025).
The test labels (a correct one and known faults) come from the same fault code as judge mode.
"""

import threading
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from labeltwin.authoring.render import pdf_to_png
from labeltwin.authoring.symbols import drawable
from labeltwin.compiler.model import RuleSet
from labeltwin.evaluation import mutations as M
from labeltwin.evaluation.photo import Pose, print_sheet, take
from labeltwin.rules.loader import Dataset
from labeltwin.verification import live_scan as core
from labeltwin_api.db import models as m
from labeltwin_api.services import labels as lsvc
from labeltwin_api.services.workflow import WorkflowError
from labeltwin_api.storage import LocalArtifactStore

NOTICE = (
    "Camera help for a person. The barcode is read; text and symbols are compared as pictures. "
    "Nothing is recorded, and this is not line clearance."
)
MAX_FRAME_BYTES = 4 * 1024 * 1024
CACHED_LABELS = 24
PHOTO_SIZE, PHOTO_WIDTH = (1600, 900), 1060

# What can be shown instead of a real label, and how it is held in the simulated picture.
TESTS: dict[str, tuple[str, Pose]] = {
    "match": ("Correct label", Pose(PHOTO_WIDTH, yaw=14, pitch=-6, roll=-5, seed=1)),
    "previous": (
        "Label from before the change",
        Pose(PHOTO_WIDTH, yaw=-13, pitch=5, roll=4, seed=2),
    ),
    "missing": ("One text is missing", Pose(PHOTO_WIDTH, yaw=10, pitch=9, roll=6, seed=3)),
    "symbol": ("One symbol is wrong", Pose(PHOTO_WIDTH, yaw=-9, pitch=-8, roll=-7, seed=4)),
    "lot": (
        "Printed lot is not the lot in the barcode",
        Pose(PHOTO_WIDTH, yaw=12, pitch=7, roll=3, seed=5),
    ),
}


@dataclass(frozen=True)
class Target:
    authored: lsvc.Authored
    reference: core.Reference
    # Made once, on first use: the artwork behind a target never changes.
    tests: dict[str, bytes | None] = field(default_factory=dict)
    photos: dict[str, bytes] = field(default_factory=dict)
    lock: threading.Lock = field(default_factory=threading.Lock)


_cache: OrderedDict[tuple[str, str], Target] = OrderedDict()
_lock = threading.Lock()


def _target(session: Session, ds: Dataset, store: LocalArtifactStore, rev_id: str) -> Target:
    rev = lsvc._revision(session, rev_id)
    if rev.sandbox or not rev.artifact_hash or not rev.preview_hash:
        raise WorkflowError(409, "NO_ARTWORK", "this label has no approved or drafted artwork")
    key = (rev_id, rev.artifact_hash)
    with _lock:
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]
    family, rules, on = lsvc._inputs(ds, session, rev.change_request_id)
    ctx = lsvc._context(session, rev.variant_id)
    a = lsvc.author(ds, family, rules, ctx, on, lsvc.layout_of(rev))
    if a.rendered is None or a.rendered.artifact_hash != rev.artifact_hash:
        raise WorkflowError(
            409, "STALE_ARTWORK", "the data behind this artwork changed; scan a newer label"
        )
    target = Target(a, core.prepare(store.get(rev.preview_hash, "png"), a.rendered.layout))
    with _lock:
        _cache[key] = target
        while len(_cache) > CACHED_LABELS:
            _cache.popitem(last=False)
    return target


def _tests(
    session: Session, ds: Dataset, rev: m.LabelRevision, target: Target
) -> dict[str, bytes | None]:
    """PDF of each test label; None where this label has nothing to make it from."""
    with target.lock:
        if not target.tests:
            target.tests.update(_make_tests(session, ds, rev, target))
    return target.tests


def _make_tests(
    session: Session, ds: Dataset, rev: m.LabelRevision, target: Target
) -> dict[str, bytes | None]:
    rendered = target.authored.rendered
    assert rendered is not None
    pdf, layout = rendered.pdf, rendered.layout
    phrases = [p.element_key for p in layout.placed if p.kind == "phrase"]
    pictures = [p.element_key for p in layout.placed if p.symbol_bbox is not None]
    slots = {s.element_key: s for s in target.authored.plan.slots}
    out: dict[str, bytes | None] = dict.fromkeys(TESTS)
    out["match"] = pdf
    if phrases:
        out["missing"] = M.remove_element(pdf, layout, phrases[0])
    if pictures:
        key = pictures[0]
        other = next(s for s in sorted(drawable()) if s != slots[key].symbol_key)
        out["symbol"] = M.wrong_symbol_image(pdf, layout, key, other)
    hri = next(s.text for s in slots.values() if s.kind == "barcode")
    out["lot"] = M.alter_hri(pdf, layout, str(hri))
    if rev.change_request_id:
        start = lsvc.starting_state_for(ds, session, rev.change_request_id).point
        _, _, on = lsvc._inputs(ds, session, rev.change_request_id)
        old = lsvc.author(
            ds, start.family, RuleSet.active(start.rules), target.authored.ctx, on
        ).rendered
        if old is not None and old.artifact_hash != rendered.artifact_hash:
            out["previous"] = old.pdf
    return out


def describe(
    session: Session, ds: Dataset, store: LocalArtifactStore, rev_id: str
) -> dict[str, Any]:
    rev = lsvc._revision(session, rev_id)
    target = _target(session, ds, store, rev_id)
    rendered = target.authored.rendered
    assert rendered is not None
    lines = {p.element_key: " ".join(p.lines) for p in rendered.layout.placed}
    code = next(p for p in rendered.layout.placed if p.kind == "barcode")
    lines[core.PRINTED_CODE] = lines[code.element_key]
    tests = _tests(session, ds, rev, target)
    return {
        "revision_id": rev_id,
        "variant_id": rev.variant_id,
        "status": rev.status,
        "codes": target.reference.codes,
        "elements": [
            {
                "key": e.key,
                "kind": e.kind,
                "text": "" if e.kind == "barcode" else lines[e.key],
            }
            for e in target.reference.elements
        ],
        "tests": [{"id": k, "title": TESTS[k][0]} for k, v in tests.items() if v is not None],
        "notice": NOTICE,
    }


def _product_of(ds: Dataset, gtin: str | None) -> str | None:
    """Which pack of this product family carries a product number."""
    if gtin is None:
        return None
    for c in ds.family.variant_contexts():
        facts = ds.family.fact_view(c["sku"], ds.baseline.revision, c["pack_level"])
        if facts.get("approved_gtin") == gtin:
            return f"{c['sku']} {'pouch' if c['pack_level'] == 'unit' else 'shelf box'}"
    return None


def check(
    session: Session, ds: Dataset, store: LocalArtifactStore, rev_id: str, frame: bytes
) -> dict[str, Any]:
    if not frame or len(frame) > MAX_FRAME_BYTES:
        raise WorkflowError(422, "BAD_FRAME", f"a frame must be 1 byte to {MAX_FRAME_BYTES}")
    target = _target(session, ds, store, rev_id)
    try:
        s = core.scan(core.read_frame(frame), target.reference)
    except core.FrameError as exc:
        raise WorkflowError(422, "BAD_FRAME", str(exc)) from exc
    other = any(ai == "01" for ai, _, _ in s.code_differences)

    def points(quad: tuple[tuple[float, float], ...]) -> list[list[float]]:
        return [[round(x, 1), round(y, 1)] for x, y in quad]

    return {
        "step": s.step,
        "frame": list(s.frame),
        "codes": s.codes,
        "code_differences": [
            {"ai": ai, "expected": want, "seen": got} for ai, want, got in s.code_differences
        ],
        "other_product": _product_of(ds, (s.codes or {}).get("01")) if other else None,
        "outline": points(s.outline),
        "elements": [{"key": e.key, "state": e.state, "quad": points(e.quad)} for e in s.elements],
        "quality": round(s.quality, 3),
    }


def photo(
    session: Session, ds: Dataset, store: LocalArtifactStore, rev_id: str, kind: str
) -> bytes:
    target = _target(session, ds, store, rev_id)
    pdf = _tests(session, ds, lsvc._revision(session, rev_id), target).get(kind)
    if pdf is None:
        raise WorkflowError(404, "NOT_FOUND", f"no test label {kind!r} for this label")
    if kind not in target.photos:
        note = "Simulated photo of a test label"
        target.photos[kind] = take(pdf_to_png(pdf), TESTS[kind][1], PHOTO_SIZE, note)[0]
    return target.photos[kind]


def sheet(session: Session, ds: Dataset, store: LocalArtifactStore, rev_id: str) -> bytes:
    """A4 pages with every test label in its real size, to print and hold in front of a camera."""
    rev = lsvc._revision(session, rev_id)
    made = _tests(session, ds, rev, _target(session, ds, store, rev_id))
    labels = [(TESTS[k][0], v) for k, v in made.items() if v is not None]
    return print_sheet(labels, f"{rev.variant_id}   {rev_id}")
