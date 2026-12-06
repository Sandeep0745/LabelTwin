"""GS1 arithmetic and element-string parsing (GS1 General Specifications). FR-33, FR-41.

Our own parser and validator, deliberately independent of any barcode library's formatting, so the
verifier never trusts a decoder's interpretation of the data.

Supported Application Identifiers (enough for UDI labels in this prototype):
  01 GTIN (14, check digit) · 11 production date · 17 expiry date (YYMMDD) · 10 lot · 21 serial
"""

import re
from dataclasses import dataclass

GS = "\x1d"  # FNC1 separator as it appears in decoded data after variable-length fields


class GS1Error(ValueError):
    """Invalid GS1 data. Callers turn this into a blocking verification finding."""


@dataclass(frozen=True)
class AISpec:
    ai: str
    name: str
    fixed_length: int | None  # None = variable length
    max_length: int
    kind: str  # "gtin" | "date" | "alnum"


AIS: dict[str, AISpec] = {
    "01": AISpec("01", "GTIN", 14, 14, "gtin"),
    "11": AISpec("11", "PROD DATE", 6, 6, "date"),
    "17": AISpec("17", "USE BY", 6, 6, "date"),
    "10": AISpec("10", "BATCH/LOT", None, 20, "alnum"),
    "21": AISpec("21", "SERIAL", None, 20, "alnum"),
}

# GS1 AI encodable character set 82, minus '(' and ')' which would make the HRI form ambiguous.
_ALNUM = re.compile(r"^[A-Za-z0-9!\"%&'*+,\-./:;<=>?_]+$")
_HRI = re.compile(r"\((\d{2})\)([^()]*)")


def gtin_check_digit(body: str) -> int:
    """Mod-10 check digit for a GTIN body (all digits except the last)."""
    if not body.isdigit():
        raise GS1Error(f"GTIN body must be digits only: {body!r}")
    total = sum(int(ch) * (3 if i % 2 == 0 else 1) for i, ch in enumerate(reversed(body)))
    return (10 - total % 10) % 10


def is_valid_gtin14(gtin: str) -> bool:
    return len(gtin) == 14 and gtin.isdigit() and gtin_check_digit(gtin[:-1]) == int(gtin[-1])


def _validate_date(value: str) -> None:
    if len(value) != 6 or not value.isdigit():
        raise GS1Error(f"date must be YYMMDD digits: {value!r}")
    month, day = int(value[2:4]), int(value[4:6])
    if not 1 <= month <= 12:
        raise GS1Error(f"invalid month in {value!r}")
    days_in_month = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1]
    if not 0 <= day <= days_in_month:  # DD=00 means "end of month" in GS1
        raise GS1Error(f"invalid day in {value!r}")


def validate_element(ai: str, value: str) -> None:
    spec = AIS.get(ai)
    if spec is None:
        raise GS1Error(f"unsupported AI ({ai})")
    if spec.fixed_length is not None and len(value) != spec.fixed_length:
        raise GS1Error(f"AI ({ai}) needs {spec.fixed_length} characters, got {len(value)}")
    if not 1 <= len(value) <= spec.max_length:
        raise GS1Error(f"AI ({ai}) length {len(value)} outside 1..{spec.max_length}")
    if spec.kind == "gtin" and not is_valid_gtin14(value):
        raise GS1Error(f"AI (01) GTIN {value!r} has an invalid check digit")
    if spec.kind == "date":
        _validate_date(value)
    if spec.kind == "alnum" and not _ALNUM.match(value):
        raise GS1Error(f"AI ({ai}) value {value!r} has characters outside the allowed set")


def build_hri(elements: list[tuple[str, str]]) -> str:
    """Build the human-readable form '(01)…(17)…(10)…', validating every element.

    Fixed-length AIs are placed first so at most one separator is needed; order is otherwise kept.
    """
    seen: set[str] = set()
    for ai, value in elements:
        if ai in seen:
            raise GS1Error(f"duplicate AI ({ai})")
        seen.add(ai)
        validate_element(ai, value)
    ordered = sorted(elements, key=lambda e: AIS[e[0]].fixed_length is None)
    return "".join(f"({ai}){value}" for ai, value in ordered)


def parse_hri(text: str, *, validate: bool = True) -> dict[str, str]:
    """Parse '(01)…(17)…' into {ai: value}."""
    matches = list(_HRI.finditer(text))
    if not matches or "".join(m.group(0) for m in matches) != text:
        raise GS1Error(f"not a GS1 HRI string: {text!r}")
    out: dict[str, str] = {}
    for m in matches:
        ai, value = m.group(1), m.group(2)
        if ai in out:
            raise GS1Error(f"duplicate AI ({ai})")
        if validate:
            validate_element(ai, value)
        out[ai] = value
    return out


def parse_element_string(raw: str, *, validate: bool = True) -> dict[str, str]:
    """Parse decoded GS1 data such as '01006141417020151728113010LOT1'.

    A GS (0x1D) separator follows any variable-length field that is not last.
    """
    out: dict[str, str] = {}
    i = 0
    while i < len(raw):
        if raw[i] == GS:
            i += 1
            continue
        ai = raw[i : i + 2]
        spec = AIS.get(ai)
        if spec is None:
            raise GS1Error(f"unsupported or malformed AI {ai!r} at position {i}")
        i += 2
        if spec.fixed_length is not None:
            value = raw[i : i + spec.fixed_length]
            i += spec.fixed_length
        else:
            end = raw.find(GS, i)
            end = len(raw) if end == -1 else end
            value = raw[i:end]
            i = end
        if ai in out:
            raise GS1Error(f"duplicate AI ({ai})")
        if validate:
            validate_element(ai, value)
        out[ai] = value
    if not out:
        raise GS1Error("empty GS1 element string")
    return out
