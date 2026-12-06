"""In-app phrase wording on top of the reviewed library file (FR-64, ADR-034).

The library file (data/approved_demo_phrases/library.yaml) stays the record of reviewed wording.
An adopted AI-assisted wording is an overlay entry that replaces or adds ONE translation: as a
DRAFT_PENDING_REVIEW text until an RA approves it, then as APPROVED_FOR_DEMO with the named
reviewer. PhraseText's own validators still apply (an approval needs reviewed_by; an AI cannot
be recorded as a human reviewer). Any overlay changes the library hash, so labels authored before
it are STALE_PHRASES at the gate: that is intended.
"""

from collections.abc import Iterable
from dataclasses import dataclass

from labeltwin.domain.catalog import Phrase, PhraseLibrary, PhraseText


@dataclass(frozen=True)
class OverlayEntry:
    phrase_key: str
    language: str
    text: PhraseText


def apply_overlay(library: PhraseLibrary, entries: Iterable[OverlayEntry]) -> PhraseLibrary:
    by_key: dict[str, dict[str, PhraseText]] = {}
    for e in entries:
        if library.phrase(e.phrase_key) is None:
            raise ValueError(f"unknown phrase {e.phrase_key!r}")
        langs = by_key.setdefault(e.phrase_key, {})
        if e.language in langs:
            raise ValueError(f"two overlay entries for {e.phrase_key} {e.language}")
        langs[e.language] = e.text
    if not by_key:
        return library
    phrases = [
        Phrase.model_validate(
            {
                "key": p.key,
                "purpose": p.purpose,
                "translations": {**p.translations, **by_key[p.key]},
            }
        )
        if p.key in by_key
        else p
        for p in library.phrases
    ]
    return library.model_copy(update={"phrases": phrases})
