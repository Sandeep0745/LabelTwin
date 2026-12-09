"""New product-fact values named in a plain sentence (FR-69, ADR-042): fixed patterns, no model.

"Shelf life is now 36 months, not 24" -> {shelf_life_months: {36}}. The old value ("not 24",
"instead of MR Unsafe", "from 24 months") is recognised and left out. A change that only says how
much ("by 6 months") gives no value: nothing is calculated from today's facts. Names and addresses
are copied from the sentence, never completed.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

_UNITS = (
    *("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven"),
    *("twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"),
)
_TENS = ("twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")
NUMBER_WORDS = {w: i for i, w in enumerate(_UNITS, 1)} | {
    t + (f"-{_UNITS[u - 1]}" if u else ""): 10 * i + u
    for i, t in enumerate(_TENS, 2)
    for u in range(10)
}
_NUMBER = (
    r"(?:\d+(?:\.\d+)?|"
    + "|".join(sorted((w.replace("-", "[ -]") for w in NUMBER_WORDS), key=len, reverse=True))
    + ")"
)
_DURATION = re.compile(rf"(?<![\w.])({_NUMBER})[\s-]*(months?|mos?\b|years?|yrs?\b)", re.I)

# Words just before a value that make it the OLD value or deny it.
_STOP = r"(?!(?:but|now|and|is|are|instead|becomes?)\b)"
_OLD = re.compile(
    r"(?:\b(?:instead of|rather than|in place of|no longer|not|never|without|cannot|stop(?:s|ped)?"
    r"|cease[sd]?|used to be)\b|n't\b)"
    rf"(?:\s+{_STOP}[\w'-]+){{0,4}}\s*$"
    rf"|\b(?:was|were|previously|formerly|no)\b(?:\s+{_STOP}[\w'-]+){{0,2}}\s*$"
    r"|\bfrom\s+(?:being\s+|the\s+|an?\s+|current(?:ly)?\s+|old\s+)*$"
    r"|\breplac(?:e|es|ed|ing)\s+(?:(?!with\b|by\b)\w+\s+){0,2}$",
    re.I,
)
# Words just after a yes/no word that deny it: "a prescription is no longer needed".
_DENIED_AFTER = re.compile(
    r"^[\s-]*(?:only\s+|status\s+|requirements?\s+|rule\s+|statement\s+)*"
    r"(?:(?:is|are|do|does|has been|have been|will be|was|were|will)\s+)?"
    r"(?:no longer|not|never|removed|dropped|withdrawn|lifted)\b",
    re.I,
)

_CHOICES: dict[str, tuple[tuple[str, str], ...]] = {
    "mri_safety": (
        ("MR Safe", r"\bMRI?[\s-]*safe\b"),
        ("MR Unsafe", r"\bMRI?[\s-]*unsafe\b"),
        ("MR Conditional", r"\bMRI?[\s-]*conditional\b"),
    ),
    "sterilization_method": (
        ("EO", r"\bethylene[\s-]?oxide\b|(?-i:\bE\.?O\b|\bEt?O\b)"),
        ("RADIATION", r"\b(?:radiation|irradiat\w+|gamma|e-?beam|electron beam)\b"),
        ("STEAM", r"\b(?:steam|autoclav\w+|moist heat)\b"),
        ("OTHER", r"\b(?:hydrogen peroxide|plasma|dry heat|nitrogen dioxide|formaldehyde)\b"),
    ),
}
# A method word counts only in a sentence about sterilisation.
_CONTEXT = {"sterilization_method": re.compile(r"sterili[sz]|autoclav|irradiat", re.I)}

_YES_NO: dict[str, tuple[str, str]] = {  # fact -> (words meaning yes, words meaning no)
    "single_use": (
        r"\b(?:single[\s-]use|one[\s-]time use|disposable)\b",
        r"\b(?:re-?us(?:able|ed|e)|multi(?:ple)?[\s-]use)\b",
    ),
    "rx_device": (
        r"\b(?:prescriptions?|Rx)\b",
        r"\b(?:over[\s-]the[\s-]counter|OTC)\b",
    ),
    "sterile": (
        r"(?<!non-)(?<!non )\bsterile\b(?=\s*(?:[.,;!?]|$|any ?more\b|now\b|and\b|from\b))",
        r"\b(?:non[\s-]?sterile|unsterile)\b",
    ),
    "has_lot_or_batch_number": (r"\b(?:lot|batch) (?:numbers?|controlled)\b", r"(?!)"),
    "has_expiration_date": (r"\b(?:expiry|expiration|use[\s-]by) dates?\b", r"(?!)"),
}

_TEXT: dict[str, str] = {
    "manufacturer_address": r"\b(?:manufacturer|company|maker)(?:['’]?s)?\s+"
    r"(?:\w+\s+){0,2}address\b"
    r"|\baddress of (?:the|our) (?:manufacturer|company)\b"
    r"|\b(?:manufacturer|company|we)\b[^.;]{0,30}\b(?:moved|relocated|moving)\b",
    "manufacturer_name": r"\b(?:manufacturer|company|maker)(?:['’]?s)?\s+(?:\w+\s+){0,2}name\b"
    r"|\bname of (?:the|our) (?:manufacturer|company)\b"
    r"|\b(?:manufacturer|company)\b[^.;]{0,30}\b(?:called|renamed|rebranded)\b",
    "device_name": r"\b(?:product|trade|device|brand)\s+name\b",
    "eu_notified_body_id": r"\bnotified body\b(?:\s+(?:number|id))?",
}
_VALUE_START = re.compile(
    r"(?:\b(?:is|to|with|becomes|be|called|named|as|now)\b|[:=])\s+(?=[A-Z0-9\"“'‘])"
)
_QUOTED_VALUE = re.compile(r"^[\"“'‘]([^\"”’]+?)[\"”'’](?!\w)")
_ABBREVIATION = r"(?:Pvt|Ltd|Inc|Co|Corp|St|Rd|Ave|No|Bros|Dr|GmbH|B\.V|S\.A)"
_NEXT_SENTENCE = re.compile(
    r"(?<!\bPvt)(?<!\bLtd)(?<!\bInc)(?<!\bCo)(?<!\bCorp)(?<!\bSt)(?<!\bRd)(?<!\bAve)(?<!\bNo)"
    r"(?<!\bBros)(?<!\bDr)[.!?]\s+(?=[A-Z])"
    r"|[.!?]\s+(?=(?:This|Please|It|We|The|That|Update|Thanks?|Also|All|Only|For|Can|Could|These|"
    r"They|Kindly|Regards|And|Use|Apply|Change)\b)"
    r"|[;\n]"
)
_TAIL = re.compile(
    r"[\s,]*\b(?:please|thanks?(?: you)?|from now on|with immediate effect|effective\b.*|"
    r"as of\b.*|starting\b.*|instead of\b.*|rather than\b.*|"
    r"(?:for|on|across) (?:all|the|every|our|only|any)\b.*)\s*[.!?]*$",
    re.I | re.S,
)


@dataclass
class FactReading:
    values: dict[str, set[Any]] = field(default_factory=dict)  # new values, as the facts store them
    named: set[str] = field(default_factory=set)  # facts mentioned, with or without a new value
    relative: set[str] = field(default_factory=set)  # "by 6 months": never calculated
    spans: list[tuple[int, int]] = field(default_factory=list)  # copied text, not read as a product


def _is_old(text: str, start: int) -> bool:
    return _OLD.search(text[:start]) is not None


def number(word: str) -> float:
    key = re.sub(r"\s+", "-", word.strip().casefold())
    return float(NUMBER_WORDS[key]) if key in NUMBER_WORDS else float(word)


def months_named(text: str) -> set[int]:
    """Every duration in the text in whole months, old or new (also checks a model's number)."""
    out = set()
    for m in _DURATION.finditer(text):
        value = number(m.group(1)) * (12 if m.group(2)[0] in "yY" else 1)
        if value == int(value) and value > 0:
            out.add(int(value))
    return out


def _read_text_value(text: str, after: int) -> tuple[str, tuple[int, int]] | None:
    """The name or address that follows, up to the end of its sentence, exactly as written."""
    for m in _VALUE_START.finditer(text, after):
        if _is_old(text, m.start()) or re.search(r"\binstead\s*$", text[: m.start()], re.I):
            continue
        rest = text[m.end() :]
        if quoted := _QUOTED_VALUE.match(rest):
            start = m.end() + quoted.start(1)
            return quoted.group(1).strip(), (start, start + len(quoted.group(1)))
        end = _NEXT_SENTENCE.search(rest)
        # A full stop that ends an abbreviation belongs to the name: "Pvt. Ltd."
        value = rest[: end.start() + (end.group(0)[0] == ".")] if end else rest
        value = _TAIL.sub("", value.strip())
        value = value.rstrip("!?, ")
        if not re.search(rf"\b{_ABBREVIATION}\.$", value):
            value = value.rstrip(".")
        if value:
            return value, (m.end(), m.end() + len(value))
    return None


def read_facts(text: str, offered: Callable[[str], bool]) -> FactReading:
    """`offered(fact)` says whether the product family models the fact."""
    out = FactReading()
    for fact, noun in _TEXT.items():
        mentions = list(re.finditer(noun, text, re.I))
        if not offered(fact) or not mentions:
            continue
        out.named.add(fact)
        for mention in reversed(mentions):
            if found := _read_text_value(text, mention.start()):
                out.values.setdefault(fact, set()).add(found[0])
                out.spans.append(found[1])
                break

    plain = list(text)  # a copied name such as "Gamma Steam Ltd." is not read as a method
    for start, end in out.spans:
        plain[start:end] = " " * (end - start)
    rest = "".join(plain)

    for fact, choices in _CHOICES.items():
        context = _CONTEXT.get(fact)
        if not offered(fact) or (context and not context.search(rest)):
            continue
        for value, pattern in choices:
            for m in re.finditer(pattern, rest, re.I):
                out.named.add(fact)
                if not _is_old(rest, m.start()):
                    out.values.setdefault(fact, set()).add(value)

    for fact, (yes, no) in _YES_NO.items():
        if not offered(fact):
            continue
        for meaning, pattern in ((True, yes), (False, no)):
            for m in re.finditer(pattern, rest, re.I):
                out.named.add(fact)
                denied = _is_old(rest, m.start()) or _DENIED_AFTER.match(rest[m.end() :])
                out.values.setdefault(fact, set()).add(not meaning if denied else meaning)

    if offered("shelf_life_months") and re.search(
        r"\bshelf[\s-]?li(?:fe|ves)\b|\bexpires?\b", rest, re.I
    ):
        out.named.add("shelf_life_months")
        for m in _DURATION.finditer(rest):
            before = rest[: m.start()]
            if re.search(r"\b(?:in|within|next|past|last|every)\s+$", before, re.I):
                continue  # when, not how long
            if re.search(
                r"\b(?:by|another|extra|additional|plus)\s+(?:an?\s+)?$", before, re.I
            ) or (re.match(r"\s*(?:more|less|longer|shorter|extra)\b", rest[m.end() :], re.I)):
                out.relative.add("shelf_life_months")
            elif not _is_old(rest, m.start()) and (months := months_named(m.group(0))):
                out.values.setdefault("shelf_life_months", set()).update(months)
    return out
