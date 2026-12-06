"""Re-check of a saved regulation snapshot against a newer saved version (FR-48, ADR-032).

Pure and offline. The *cited* snapshot is the file the rules' `source.evidence_ref` points to
(data/sources/<name>.json); newer versions are saved beside it in data/sources/versions/<name>/.
The comparison is clause by clause on the saved excerpts and names the rules citing each changed
clause. It never edits a rule, a snapshot or a label: a changed cited clause goes to review.

Limits, stated in every answer: this re-checks saved text on request; it is not continuous
monitoring, it sees only the clauses that were saved, and a SIMULATED version is demo text, not law.
"""

import difflib
import json
import re
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from labeltwin.domain.hashing import content_hash

CHECKER_VERSION = "source-recheck-0.1.0"
VERSIONS_DIR = "versions"

ClauseStatus = Literal["UNCHANGED", "FORMAT_ONLY", "CHANGED", "ADDED", "REMOVED"]
Severity = Literal["BLOCK", "REVIEW", "INFO"]
_SEVERITY_ORDER = {"BLOCK": 0, "REVIEW": 1, "INFO": 2}
_TOKEN = re.compile(r"\w+|[^\w\s]|\s+")  # words, single punctuation marks, runs of space
_QUOTES = str.maketrans(
    {
        "“": '"',
        "”": '"',
        "„": '"',
        "‘": "'",
        "’": "'",
        "–": "-",
        "—": "-",
        " ": " ",
    }
)


class SnapshotError(ValueError):
    pass


@dataclass(frozen=True)
class Snapshot:
    name: str  # file name, e.g. "ecfr-21-801.json" or "2026-12-05-SIMULATED.json"
    source_id: str
    title: str
    provenance: str
    retrieved_at: str
    as_of: str
    note: str | None
    excerpts: Mapping[str, str]
    recorded_sha256: str

    @property
    def actual_sha256(self) -> str:
        return content_hash(dict(self.excerpts))

    @property
    def integrity_ok(self) -> bool:
        return self.actual_sha256 == self.recorded_sha256

    def summary(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "source_id": self.source_id,
            "title": self.title,
            "provenance": self.provenance,
            "retrieved_at": self.retrieved_at,
            "as_of": self.as_of,
            "note": self.note,
            "clauses": len(self.excerpts),
            "excerpts_sha256": self.recorded_sha256,
            "integrity_ok": self.integrity_ok,
        }


def snapshot_from_doc(name: str, doc: Mapping[str, Any]) -> Snapshot:
    try:
        excerpts = doc["excerpts"]
        if not isinstance(excerpts, dict) or not all(
            isinstance(k, str) and isinstance(v, str) for k, v in excerpts.items()
        ):
            raise SnapshotError(f"{name}: excerpts must map clause names to text")
        retrieved = str(doc["retrieved_at"])
        as_of = doc.get("as_of") or doc.get("ecfr_date") or retrieved[:10]
        return Snapshot(
            name=name,
            source_id=str(doc["source_id"]),
            title=str(doc.get("title", "")),
            provenance=str(doc["provenance"]),
            retrieved_at=retrieved,
            as_of=str(as_of),
            note=doc.get("note"),
            excerpts=dict(excerpts),
            recorded_sha256=str(doc["excerpts_sha256"]),
        )
    except KeyError as exc:
        raise SnapshotError(f"{name}: missing field {exc.args[0]!r}") from exc


def load_snapshot(path: Path) -> Snapshot:
    try:
        doc = json.loads(path.read_text("utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SnapshotError(f"{path.name}: unreadable ({exc})") from exc
    if not isinstance(doc, dict):
        raise SnapshotError(f"{path.name}: not a JSON object")
    return snapshot_from_doc(path.name, doc)


def list_versions(sources_dir: Path, stem: str) -> list[Snapshot]:
    """Newer saved versions of data/sources/<stem>.json, oldest first."""
    folder = sources_dir / VERSIONS_DIR / stem
    if not folder.is_dir():
        return []
    versions = [load_snapshot(p) for p in folder.glob("*.json")]
    return sorted(versions, key=lambda v: (v.as_of, v.retrieved_at, v.name))


def cited_clauses(
    refs: Iterable[tuple[str, str | None]], source_file: str
) -> dict[str, tuple[str, ...]]:
    """clause -> rule keys citing it, from (rule key, evidence_ref) pairs. An evidence_ref is
    'data/sources/<file>#<clause>[,<clause>...]'; refs to other files are ignored."""
    out: dict[str, set[str]] = {}
    for rule_key, ref in refs:
        if not ref or "#" not in ref:
            continue
        path, anchors = ref.split("#", 1)
        if Path(path).name != source_file:
            continue
        for clause in (a.strip() for a in anchors.split(",")):
            if clause:
                out.setdefault(clause, set()).add(rule_key)
    return {k: tuple(sorted(v)) for k, v in sorted(out.items())}


def normalise(text: str) -> str:
    """Text with typography and spacing differences removed (quotes, dashes, NBSP, NFKC)."""
    return " ".join(unicodedata.normalize("NFKC", text).translate(_QUOTES).split())


@dataclass(frozen=True)
class Segment:
    op: Literal["same", "added", "removed"]
    text: str


def diff_text(old: str, new: str) -> tuple[Segment, ...]:
    """Word-level difference. Joining same+removed gives `old`, same+added gives `new`, exactly;
    words are matched on their normalised form, so typography alone does not split a match."""
    a, b = _TOKEN.findall(old), _TOKEN.findall(new)
    matcher = difflib.SequenceMatcher(
        None, [normalise(t) for t in a], [normalise(t) for t in b], autojunk=False
    )
    out: list[Segment] = []

    def add(op: Literal["same", "added", "removed"], text: str) -> None:
        if not text:
            return
        if out and out[-1].op == op:
            out[-1] = Segment(op, out[-1].text + text)
        else:
            out.append(Segment(op, text))

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            # Same words, possibly different spacing or quotes: keep both sides exact.
            old_part, new_part = "".join(a[i1:i2]), "".join(b[j1:j2])
            if old_part == new_part:
                add("same", old_part)
            else:
                add("removed", old_part)
                add("added", new_part)
        else:
            add("removed", "".join(a[i1:i2]))
            add("added", "".join(b[j1:j2]))
    return tuple(out)


@dataclass(frozen=True)
class ClauseChange:
    clause: str
    status: ClauseStatus
    cited_by: tuple[str, ...]
    segments: tuple[Segment, ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "clause": self.clause,
            "status": self.status,
            "cited_by": list(self.cited_by),
            "segments": [{"op": s.op, "text": s.text} for s in self.segments],
        }


@dataclass(frozen=True)
class Finding:
    code: str
    severity: Severity
    clause: str | None
    rules: tuple[str, ...]
    detail: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "severity": self.severity,
            "clause": self.clause,
            "rules": list(self.rules),
            "detail": self.detail,
        }


@dataclass(frozen=True)
class RecheckReport:
    cited: Snapshot
    compared: Snapshot
    changes: tuple[ClauseChange, ...]
    findings: tuple[Finding, ...]
    verdict: Literal["NO_CITED_CHANGE", "REVIEW_REQUIRED", "CANNOT_COMPARE"]
    checker_version: str = CHECKER_VERSION

    @property
    def rules_to_review(self) -> dict[str, tuple[str, ...]]:
        """rule key -> clauses that need its re-review."""
        out: dict[str, set[str]] = {}
        for f in self.findings:
            if f.severity == "REVIEW" and f.clause is not None:
                for rule in f.rules:
                    out.setdefault(rule, set()).add(f.clause)
        return {k: tuple(sorted(v)) for k, v in sorted(out.items())}

    def as_dict(self) -> dict[str, Any]:
        return {
            "source_id": self.cited.source_id,
            "cited": self.cited.summary(),
            "compared": self.compared.summary(),
            "verdict": self.verdict,
            "changes": [c.as_dict() for c in self.changes],
            "findings": [f.as_dict() for f in self.findings],
            "checker_version": self.checker_version,
        }


def _compare_clause(clause: str, old: str | None, new: str | None) -> ClauseStatus:
    if old is None:
        return "ADDED"
    if new is None:
        return "REMOVED"
    if old == new:
        return "UNCHANGED"
    return "FORMAT_ONLY" if normalise(old) == normalise(new) else "CHANGED"


def recheck(
    cited: Snapshot, compared: Snapshot, citing: Mapping[str, Sequence[str]]
) -> RecheckReport:
    """Compare the cited snapshot with a newer saved version. `citing` maps clause -> rule keys
    (see cited_clauses); include proposed rules there if they should be named too."""
    findings: list[Finding] = []
    if compared.provenance == "SIMULATED":
        findings.append(
            Finding(
                "SIMULATED_VERSION",
                "INFO",
                None,
                (),
                f"{compared.name} is SIMULATED demo text, not law: no such amendment "
                "was published.",
            )
        )
    blocked = False
    for snap in (cited, compared):
        if not snap.integrity_ok:
            blocked = True
            findings.append(
                Finding(
                    "SNAPSHOT_INTEGRITY_FAILED",
                    "BLOCK",
                    None,
                    (),
                    f"{snap.name}: excerpts hash {snap.actual_sha256} does not match the recorded "
                    f"{snap.recorded_sha256}; the file was edited or damaged after it was saved.",
                )
            )
    if cited.source_id != compared.source_id:
        blocked = True
        findings.append(
            Finding(
                "SOURCE_MISMATCH",
                "BLOCK",
                None,
                (),
                f"{compared.name} is {compared.source_id}, not {cited.source_id}.",
            )
        )
    if blocked:
        return RecheckReport(cited, compared, (), _sorted(findings), "CANNOT_COMPARE")

    changes: list[ClauseChange] = []
    for clause in sorted(set(cited.excerpts) | set(compared.excerpts)):
        old, new = cited.excerpts.get(clause), compared.excerpts.get(clause)
        status = _compare_clause(clause, old, new)
        rules = tuple(citing.get(clause, ()))
        segments = diff_text(old or "", new or "") if status != "UNCHANGED" else ()
        changes.append(ClauseChange(clause, status, rules, segments))
        if status == "CHANGED" and rules:
            findings.append(
                Finding(
                    "CITED_CLAUSE_CHANGED",
                    "REVIEW",
                    clause,
                    rules,
                    f"{clause} changed; re-review the rule(s) citing it before relying on them.",
                )
            )
        elif status == "CHANGED":
            findings.append(
                Finding(
                    "UNCITED_CLAUSE_CHANGED",
                    "INFO",
                    clause,
                    (),
                    f"{clause} changed; no rule cites it (check whether coverage is missing).",
                )
            )
        elif status == "REMOVED" and rules:
            findings.append(
                Finding(
                    "CITED_CLAUSE_REMOVED",
                    "REVIEW",
                    clause,
                    rules,
                    f"{clause} is not in {compared.name}; the citing rule(s) may rest on "
                    "repealed or renumbered text.",
                )
            )
        elif status == "ADDED":
            findings.append(
                Finding(
                    "CLAUSE_ADDED",
                    "INFO",
                    clause,
                    (),
                    f"{clause} is new in {compared.name}; no rule cites it yet.",
                )
            )
        elif status == "FORMAT_ONLY":
            findings.append(
                Finding(
                    "FORMAT_ONLY_CHANGE",
                    "INFO",
                    clause,
                    rules,
                    f"{clause}: only quotes, dashes or spacing differ; the words are the same.",
                )
            )
    for clause, anchored in citing.items():
        if clause not in cited.excerpts:
            findings.append(
                Finding(
                    "CITATION_ANCHOR_MISSING",
                    "REVIEW",
                    clause,
                    tuple(anchored),
                    f"rule(s) cite {clause}, which the cited snapshot {cited.name} does not hold.",
                )
            )
    review = any(f.severity == "REVIEW" for f in findings)
    return RecheckReport(
        cited,
        compared,
        tuple(changes),
        _sorted(findings),
        "REVIEW_REQUIRED" if review else "NO_CITED_CHANGE",
    )


def _sorted(findings: list[Finding]) -> tuple[Finding, ...]:
    return tuple(
        sorted(findings, key=lambda f: (_SEVERITY_ORDER[f.severity], f.code, f.clause or ""))
    )
