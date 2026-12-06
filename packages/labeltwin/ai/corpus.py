"""Curated, hashed source corpus and BM25 retrieval for AODCL (PROJECT.md §3.8 step [1]).

Official text is read from the saved snapshots in data/sources/, never from model memory, and is
re-hashed on every load. Passages keep exact (start, end) offsets into their document so the
evidence gate can check `text[start:end] == quoted_text`.
"""

import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from labeltwin.domain.hashing import sha256_hex

CORPUS_DIR = Path(__file__).resolve().parents[3] / "data" / "ai_corpus"
_WORD = re.compile(r"[a-z0-9]+")
_CLAUSE = re.compile(r"(?=\([a-z]\) )")
_STOP = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "for",
        "from",
        "has",
        "in",
        "is",
        "it",
        "of",
        "on",
        "or",
        "our",
        "that",
        "the",
        "their",
        "this",
        "to",
        "with",
        "do",
        "does",
        "not",
        "we",
        "us",
    ]
)


@dataclass(frozen=True)
class Document:
    id: str
    title: str
    jurisdiction: str
    text: str
    url: str | None
    rights: str
    provenance: str
    eligible_as_evidence: bool

    @property
    def sha256(self) -> str:
        return f"sha256:{sha256_hex(self.text)}"


@dataclass(frozen=True)
class Passage:
    document_id: str
    start: int
    end: int
    text: str
    score: float = 0.0


@dataclass(frozen=True)
class Task:
    id: str
    kind: str
    title: str
    change_summary: str
    corpus: tuple[str, ...]
    expected: dict[str, Any]


def load_corpus(root: Path = CORPUS_DIR) -> dict[str, Document]:
    raw = yaml.safe_load((root / "corpus.yaml").read_text(encoding="utf-8"))
    repo = root.parents[1]
    docs = {}
    for d in raw["documents"]:
        if "inline_text" in d:
            text = d["inline_text"]
        else:
            snap = json.loads((repo / d["source_file"]).read_text(encoding="utf-8"))
            text = snap["excerpts"][d["excerpt_key"]]
        docs[d["id"]] = Document(
            d["id"],
            d["title"],
            d["jurisdiction"],
            text,
            d.get("url"),
            d["rights"],
            d["provenance"],
            bool(d["eligible_as_evidence"]),
        )
    return docs


def load_tasks(root: Path = CORPUS_DIR) -> dict[str, Task]:
    raw = yaml.safe_load((root / "tasks.yaml").read_text(encoding="utf-8"))
    return {
        t["id"]: Task(
            t["id"], t["kind"], t["title"], t["change_summary"], tuple(t["corpus"]), t["expected"]
        )
        for t in raw["tasks"]
    }


def passages(doc: Document) -> list[Passage]:
    """Split at clause markers '(a) ', '(b) ', ... keeping exact offsets."""
    cuts = [0, *(m.start() for m in _CLAUSE.finditer(doc.text)), len(doc.text)]
    out = []
    for a, b in zip(cuts, cuts[1:], strict=False):
        piece = doc.text[a:b]
        lead = len(piece) - len(piece.lstrip())
        trail = len(piece.rstrip())
        if piece.strip():
            out.append(Passage(doc.id, a + lead, a + trail, doc.text[a + lead : a + trail]))
    return out


def _tokens(text: str) -> list[str]:
    return [w for w in _WORD.findall(text.lower()) if w not in _STOP]


def retrieve(query: str, docs: list[Document], k: int = 3) -> list[Passage]:
    """BM25 (k1=1.5, b=0.75) over the passages of the given documents; zero-score passages are
    never returned, so an unrelated corpus yields no evidence at all."""
    pool = [p for d in docs for p in passages(d)]
    if not pool:
        return []
    toks = [_tokens(p.text) for p in pool]
    avg = sum(map(len, toks)) / len(toks)
    df = Counter(w for t in toks for w in set(t))
    n = len(pool)
    q = _tokens(query)
    scored = []
    for p, t in zip(pool, toks, strict=True):
        tf = Counter(t)
        s = 0.0
        for w in q:
            if tf[w]:
                idf = math.log(1 + (n - df[w] + 0.5) / (df[w] + 0.5))
                s += idf * tf[w] * 2.5 / (tf[w] + 1.5 * (0.25 + 0.75 * len(t) / avg))
        if s > 0:
            scored.append(Passage(p.document_id, p.start, p.end, p.text, round(s, 4)))
    scored.sort(key=lambda p: (-p.score, p.document_id, p.start))
    return scored[:k]
