"""Translation check of EN/DE/FR label text (FR-47, ADR-031; case study approach #6).

Consistency, not meaning. For a translation it checks that the numbers with their units and the
codes are the same as in English, that the glossary's preferred terms are used, that phrase text
was actually translated, that every element appears in every language and that each language's
wording is approved. A fluent but wrong translation that uses the right terms and figures passes:
judging meaning needs a qualified translator. The glossary is AI-provisional (backlog H-8), so its
findings go to review and never block. Deterministic: no AI, no network.
"""

import re
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Literal

import yaml

from labeltwin.authoring.slots import Slot, SlotPlan
from labeltwin.domain.catalog import PhraseLibrary
from labeltwin.rules.loader import DATA_DIR
from labeltwin.verification.upload_check import normalise
from labeltwin.verification.verify import APPROVED

CHECKER_VERSION = "translation-check-0.1.0"
GLOSSARY_FILE = DATA_DIR / "translations" / "glossary.yaml"
Severity = Literal["blocking", "review", "info"]
_LANG_ORDER = {"en": 0, "de": 1, "fr": 2}


# ---- glossary ----


@dataclass(frozen=True)
class Term:
    key: str
    en: tuple[str, ...]
    forms: Mapping[str, tuple[str, ...]]  # language -> accepted forms
    avoid: Mapping[str, tuple[str, ...]]  # language -> non-preferred forms
    source: str = ""


@dataclass(frozen=True)
class Glossary:
    terms: tuple[Term, ...]
    invariant: frozenset[str]
    reviewer_kind: str
    provenance: str
    written_by: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "reviewer_kind": self.reviewer_kind,
            "provenance": self.provenance,
            "written_by": self.written_by,
            "invariant": sorted(self.invariant),
            "terms": [
                {
                    "key": t.key,
                    "en": list(t.en),
                    **{lang: list(f) for lang, f in t.forms.items()},
                    "avoid": {lang: list(f) for lang, f in t.avoid.items()},
                    "source": t.source,
                }
                for t in self.terms
            ],
        }


def _strings(value: Any, where: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not value or not all(isinstance(v, str) for v in value):
        raise ValueError(f"{where}: expected a non-empty list of strings")
    return tuple(value)


def load_glossary(path: Path = GLOSSARY_FILE) -> Glossary:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    terms = []
    for t in raw["terms"]:
        key = str(t["key"])
        langs = {k for k in t if re.fullmatch(r"[a-z]{2}", k)} - {"en"}
        terms.append(
            Term(
                key,
                _strings(t["en"], f"{key}.en"),
                {lang: _strings(t[lang], f"{key}.{lang}") for lang in sorted(langs)},
                {
                    lang: _strings(v, f"{key}.avoid.{lang}")
                    for lang, v in (t.get("avoid") or {}).items()
                },
                str(t.get("source", "")),
            )
        )
    keys = [t.key for t in terms]
    if len(keys) != len(set(keys)):
        raise ValueError("duplicate glossary term key")
    return Glossary(
        tuple(terms),
        frozenset(_strings(raw["invariant"], "invariant")),
        str(raw["reviewer_kind"]),
        str(raw["provenance"]),
        str(raw.get("written_by", "")),
    )


def _word(form: str) -> re.Pattern[str]:
    """Whole words, any capitalisation: 'Steril' is not found inside 'Sterilisiert'."""
    f = normalise(form)
    left = r"(?<!\w)" if re.match(r"\w", f[0]) else ""
    right = r"(?!\w)" if re.match(r"\w", f[-1]) else ""
    return re.compile(left + re.escape(f) + right, re.IGNORECASE)


def _has(text: str, forms: Iterable[str]) -> str | None:
    t = normalise(text)
    for f in forms:
        m = _word(f).search(t)
        if m:
            return m.group(0)
    return None


# ---- numbers, units and codes ----

_UNITS: tuple[tuple[str, str], ...] = (  # pattern, canonical unit; longest first where it matters
    (r"French|Fr|Ch|CH", "Fr"),
    (r"°\s?C", "°C"),
    (r"°\s?F", "°F"),
    (r"%", "%"),
    (r"cm", "cm"),
    (r"mm", "mm"),
    (r"mL|ml", "mL"),
    (r"kg", "kg"),
    (r"mg", "mg"),
    (r"(?i:months?|monate?n?|mois)", "month"),
    (r"(?i:years?|jahre?n?|ans?)", "year"),
    (r"(?i:weeks?|wochen?|semaines?)", "week"),
    (r"(?i:days?|tage?n?|jours?)", "day"),
    (r"(?i:hours?|stunden?|heures?)", "hour"),
    (r"m", "m"),
    (r"L", "L"),
    (r"g", "g"),
    (r"h", "hour"),
)
_UNIT_RE = "|".join(f"(?P<u{i}>{p})" for i, (p, _) in enumerate(_UNITS))
_NUMBER = re.compile(rf"(?<![\w.,])(\d+(?:[.,]\d+)*)(?:\s?(?:{_UNIT_RE})(?![^\W\d_]))?")
_CODE = re.compile(r"[A-Z0-9][A-Za-z0-9\-./]*")
_EDGE = ".,;:()[]{}\"'"


@dataclass(frozen=True)
class Figures:
    numbers: Counter[tuple[str, str | None]] = field(default_factory=Counter)
    codes: Counter[str] = field(default_factory=Counter)

    def numbers_text(self) -> list[str]:
        return sorted(f"{v} {u}" if u else v for v, u in self.numbers.elements())


def _is_code(token: str) -> bool:
    """Reference numbers, lot codes, notified-body numbers: copied, never translated."""
    return (
        bool(_CODE.fullmatch(token))
        and any(c.isdigit() for c in token)
        and any(c.isupper() for c in token)
    )


def _value(raw: str, language: str) -> str:
    grouped = (
        r"^\d{1,3}(?:,\d{3})+(?:\.\d+)?$" if language == "en" else r"^\d{1,3}(?:\.\d{3})+(?:,\d+)?$"
    )
    if re.match(grouped, raw):
        raw = raw.replace(",", "") if language == "en" else raw.replace(".", "")
    raw = raw.replace(",", ".")
    try:
        return format(Decimal(raw).normalize(), "f")
    except InvalidOperation:
        return raw


def figures(text: str, language: str) -> Figures:
    """Numbers with their units (decimal comma read as a decimal outside English; Fr = Ch) and
    codes (REF, lot, notified body) in a text."""
    t = normalise(text)
    codes: Counter[str] = Counter()
    kept = []
    for token in t.split(" "):
        core = token.strip(_EDGE)
        if _is_code(core):
            codes[core] += 1
            kept.append(" ")
        else:
            kept.append(token)
    numbers: Counter[tuple[str, str | None]] = Counter()
    for m in _NUMBER.finditer(" ".join(kept)):
        unit = next(
            (_UNITS[i][1] for i in range(len(_UNITS)) if m.group(f"u{i}") is not None), None
        )
        numbers[(_value(m.group(1), language), unit)] += 1
    return Figures(numbers, codes)


# ---- findings and report ----


@dataclass(frozen=True)
class TranslationFinding:
    check_id: str
    severity: Severity
    language: str | None
    item: str  # phrase key or element key
    message: str
    expected: Any = None
    actual: Any = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "check_id": self.check_id,
            "severity": self.severity,
            "language": self.language,
            "item": self.item,
            "message": self.message,
            "expected": self.expected,
            "actual": self.actual,
        }


@dataclass(frozen=True)
class TranslationReport:
    scope: Literal["library", "label_set", "candidate"]
    languages: tuple[str, ...]
    findings: tuple[TranslationFinding, ...]
    matrix: Mapping[str, Mapping[str, str]] = field(default_factory=dict)  # library
    rows: tuple[Mapping[str, Any], ...] = ()  # label set
    checker_version: str = CHECKER_VERSION

    @property
    def verdict(self) -> str:
        sev = {f.severity for f in self.findings}
        if "blocking" in sev:
            return "BLOCKED"
        return "REVIEW_REQUIRED" if "review" in sev else "SELECTED_CHECKS_PASSED"

    def as_dict(self) -> dict[str, Any]:
        return {
            "scope": self.scope,
            "verdict": self.verdict,
            "checker_version": self.checker_version,
            "languages": list(self.languages),
            "counts": {
                s: sum(f.severity == s for f in self.findings)
                for s in ("blocking", "review", "info")
            },
            "findings": [f.as_dict() for f in self.findings],
            "matrix": {k: dict(v) for k, v in self.matrix.items()},
            "rows": [dict(r) for r in self.rows],
        }


def _ordered(langs: Iterable[str]) -> tuple[str, ...]:
    return tuple(sorted(set(langs), key=lambda x: (_LANG_ORDER.get(x, 9), x)))


# ---- comparing one text with its English source ----


def compare_texts(
    item: str,
    source: str,
    target: str,
    language: str,
    glossary: Glossary,
    *,
    phrase: bool = True,
) -> list[TranslationFinding]:
    """`source` is the English text; `phrase`: library wording, which must be translated."""
    out: list[TranslationFinding] = []
    fs, ft = figures(source, "en"), figures(target, language)
    if fs.numbers != ft.numbers:
        out.append(
            TranslationFinding(
                "NUMBER_UNIT_MISMATCH",
                "blocking",
                language,
                item,
                "the numbers or units differ from the English text",
                fs.numbers_text(),
                ft.numbers_text(),
            )
        )
    if fs.codes != ft.codes:
        out.append(
            TranslationFinding(
                "CODE_MISMATCH",
                "blocking",
                language,
                item,
                "a code (reference, lot, notified body) differs from the English text",
                sorted(fs.codes.elements()),
                sorted(ft.codes.elements()),
            )
        )
    for term in glossary.terms:
        en = _has(source, term.en)
        forms = term.forms.get(language)
        if en is None or not forms:
            continue
        if _has(target, forms) is None:
            out.append(
                TranslationFinding(
                    "GLOSSARY_TERM_MISSING",
                    "review",
                    language,
                    item,
                    (
                        f"English '{en}' should appear as '{forms[0]}' (glossary {term.key}, "
                        "AI-provisional)"
                    )
                    if phrase
                    else (
                        f"English '{en}' is printed on the {language} label; the {language} "
                        f"term is '{forms[0]}' (glossary {term.key}, AI-provisional). This text "
                        "is built from product data, not the phrase library, and is not "
                        "localised in this prototype"
                    ),
                    list(forms),
                    None,
                )
            )
        avoided = _has(target, term.avoid.get(language, ()))
        if avoided is not None:
            out.append(
                TranslationFinding(
                    "GLOSSARY_AVOIDED_TERM",
                    "review",
                    language,
                    item,
                    f"'{avoided}' is not the glossary's preferred form (glossary {term.key}, "
                    "AI-provisional)",
                    list(forms),
                    avoided,
                )
            )
    if phrase and language != "en" and normalise(source).casefold() == normalise(target).casefold():
        words = set(re.findall(r"[^\W\d_]+", normalise(target)))
        if words - glossary.invariant:
            out.append(
                TranslationFinding(
                    "UNTRANSLATED",
                    "review",
                    language,
                    item,
                    "the text is the same as the English text",
                    None,
                    normalise(target),
                )
            )
    return out


# ---- the three checks ----


def check_candidate(
    library: PhraseLibrary, glossary: Glossary, phrase_key: str, language: str, text: str
) -> TranslationReport:
    """A proposed translation of a library phrase, checked before anyone approves it. The library
    is not changed: a new wording still enters as a draft and needs a human approval."""
    phrase = library.phrase(phrase_key)
    if phrase is None:
        raise KeyError(phrase_key)
    if language == "en":
        raise ValueError("English is the source text; give a translation")
    if not text.strip():
        raise ValueError("the proposed text is empty")
    source = phrase.translations.get("en")
    if source is None:
        raise ValueError(f"{phrase_key} has no English text to compare with")
    findings = compare_texts(phrase_key, source.text, text, language, glossary)
    return TranslationReport("candidate", ("en", language), tuple(findings))


def languages_needed(plans: Iterable[tuple[str, SlotPlan]]) -> dict[str, set[str]]:
    """phrase key -> the languages of the label variants whose planned content uses it."""
    needed: dict[str, set[str]] = {}
    for language, plan in plans:
        for slot in plan.slots:
            if slot.phrase_key:
                needed.setdefault(slot.phrase_key, set()).add(language)
    return needed


def check_library(
    library: PhraseLibrary, glossary: Glossary, needed: Mapping[str, set[str]]
) -> TranslationReport:
    languages = _ordered(
        [lang for p in library.phrases for lang in p.translations]
        + [lang for langs in needed.values() for lang in langs]
    )
    findings: list[TranslationFinding] = []
    matrix: dict[str, dict[str, str]] = {}
    for p in library.phrases:
        row = matrix.setdefault(p.key, {})
        en = p.translations.get("en")
        for lang in languages:
            tr = p.translations.get(lang)
            need = lang in needed.get(p.key, set())
            if tr is None:
                row[lang] = "MISSING" if need else "NOT_TRANSLATED"
                if need:
                    findings.append(
                        TranslationFinding(
                            "MISSING_TRANSLATION",
                            "blocking",
                            lang,
                            p.key,
                            f"a {lang} label needs this phrase but it has no {lang} text",
                        )
                    )
                continue
            row[lang] = tr.status
            if tr.status != APPROVED:
                findings.append(
                    TranslationFinding(
                        "NOT_APPROVED",
                        "blocking" if need else "info",
                        lang,
                        p.key,
                        f"the {lang} text is {tr.status}"
                        + ("; a label needs it" if need else "; no label needs it today"),
                        APPROVED,
                        tr.status,
                    )
                )
            if lang != "en" and en is not None:
                findings += compare_texts(p.key, en.text, tr.text, lang, glossary)
    return TranslationReport("library", languages, tuple(findings), matrix)


def check_label_set(
    plans: Mapping[str, SlotPlan], glossary: Glossary, reference: str = "en"
) -> TranslationReport:
    """The language versions of one SKU, pack level and market, as planned for drafting."""
    languages = _ordered(plans)
    ref = reference if reference in plans else languages[0]
    findings: list[TranslationFinding] = []
    if len(languages) == 1:
        findings.append(
            TranslationFinding(
                "SINGLE_LANGUAGE",
                "info",
                ref,
                "*",
                "this market has one label language: there is nothing to compare across "
                "languages; approval and planning were still checked",
            )
        )
    by_lang: dict[str, dict[str, Slot]] = {}
    for lang in languages:
        plan = plans[lang]
        for key, problem in plan.issues:
            findings.append(TranslationFinding("PLAN_ISSUE", "blocking", lang, key, problem))
        by_lang[lang] = {s.element_key: s for s in plan.slots}
        for s in plan.slots:
            if s.phrase_key and s.phrase_status != APPROVED:
                findings.append(
                    TranslationFinding(
                        "NOT_APPROVED",
                        "blocking",
                        lang,
                        s.element_key,
                        f"the {lang} wording {s.phrase_key} is {s.phrase_status}",
                        APPROVED,
                        s.phrase_status,
                    )
                )
    keys = list(dict.fromkeys(k for lang in (ref, *languages) for k in by_lang[lang]))
    rows = []
    for key in keys:
        present = {lang: by_lang[lang].get(key) for lang in languages}
        kind = next(slot.kind for slot in present.values() if slot is not None)
        rows.append(
            {
                "element_key": key,
                "kind": kind,
                "texts": {lang: x.text if x else None for lang, x in present.items()},
            }
        )
        for lang, slot in present.items():
            if slot is None:
                findings.append(
                    TranslationFinding(
                        "MISSING_IN_LANGUAGE",
                        "blocking",
                        lang,
                        key,
                        f"the element is on the {', '.join(x for x, y in present.items() if y)} "
                        f"label but not on the {lang} label",
                    )
                )
        base = present.get(ref)
        if base is None:
            continue
        for lang, slot in present.items():
            if lang == ref or slot is None:
                continue
            if base.kind == "barcode" or slot.kind == "barcode":
                if dict(base.gs1 or {}) != dict(slot.gs1 or {}):
                    findings.append(
                        TranslationFinding(
                            "CODE_MISMATCH",
                            "blocking",
                            lang,
                            key,
                            "the barcode data differs between languages",
                            dict(base.gs1 or {}),
                            dict(slot.gs1 or {}),
                        )
                    )
                continue
            findings += compare_texts(
                key, base.text, slot.text, lang, glossary, phrase=slot.phrase_key is not None
            )
    return TranslationReport("label_set", languages, tuple(findings), rows=tuple(rows))
