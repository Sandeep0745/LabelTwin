"""Enterprise source adapter: PLM / ERP / RIM / GUDID record exports -> observation changes
(FR-12, ADR-009 extension, 7 Dec 2026). Pure and offline: the caller reads the export file.

Each record is one value of one field for one SKU from one system. The adapter:
  * validates every record (system, known SKU, fact-key syntax, non-empty record_id);
  * drops exact re-deliveries of the same record_id (DUPLICATE) and refuses a record_id that
    arrives with a different content (RECORD_ID_REUSED);
  * refuses one system giving two values for one SKU/field in one export (SAME_SYSTEM_CONFLICT):
    the adapter never picks a winner;
  * groups the rest into ObservationsChange specs. Disagreement *between* systems is kept as-is;
    the compiler marks the fact CONFLICT and a human resolves it (I-5).
It never writes facts: its output goes through the governed change workflow like any change.
"""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from labeltwin.compiler.changes import ObservationsChange
from labeltwin.domain.catalog import ProductFamily
from labeltwin.domain.enums import SourceSystem

ADAPTER_VERSION = "source-adapter-0.1.0"
REQUIRED = ("record_id", "system", "sku", "field_key", "value")
_FACT_KEY = re.compile(r"^[a-z][a-z0-9_]*$")
ENTERPRISE_SYSTEMS = {s.value for s in SourceSystem} - {SourceSystem.FIXTURE.value}


@dataclass(frozen=True)
class AdapterIssue:
    code: str
    record_id: str | None
    detail: str

    def as_dict(self) -> dict[str, Any]:
        return {"code": self.code, "record_id": self.record_id, "detail": self.detail}


@dataclass
class AdapterResult:
    changes: list[ObservationsChange] = field(default_factory=list)
    issues: list[AdapterIssue] = field(default_factory=list)
    duplicates: int = 0

    @property
    def refused(self) -> list[AdapterIssue]:
        return [i for i in self.issues if i.code != "DUPLICATE"]

    def as_dict(self) -> dict[str, Any]:
        return {
            "changes": [c.model_dump(mode="json") for c in self.changes],
            "issues": [i.as_dict() for i in self.issues],
            "duplicates": self.duplicates,
            "adapter_version": ADAPTER_VERSION,
        }


def _value(raw: Any) -> Any:
    """CSV exports carry text: numbers become numbers, true/false booleans; else unchanged."""
    if not isinstance(raw, str):
        return raw
    s = raw.strip()
    if s.lower() in ("true", "false"):
        return s.lower() == "true"
    try:
        return int(s)
    except ValueError:
        pass
    try:
        return float(s)
    except ValueError:
        return s


def adapt(records: Iterable[Mapping[str, Any]], family: ProductFamily) -> AdapterResult:
    out = AdapterResult()
    skus = {s.id for s in family.skus}
    seen: dict[str, tuple[str, str, str, Any]] = {}
    grouped: dict[tuple[str, str], dict[str, Any]] = {}
    for n, rec in enumerate(records, 1):
        rid = str(rec.get("record_id") or "").strip() or None
        missing = [k for k in REQUIRED if rec.get(k) in (None, "")]
        if missing:
            out.issues.append(AdapterIssue("SCHEMA", rid, f"record {n}: missing {missing}"))
            continue
        assert rid is not None
        system, sku, key = str(rec["system"]).upper(), str(rec["sku"]), str(rec["field_key"])
        value = _value(rec["value"])
        if system not in ENTERPRISE_SYSTEMS:
            out.issues.append(AdapterIssue("UNKNOWN_SYSTEM", rid, f"{system!r}"))
            continue
        if sku not in skus:
            out.issues.append(AdapterIssue("UNKNOWN_SKU", rid, f"{sku!r}"))
            continue
        if not _FACT_KEY.fullmatch(key):
            out.issues.append(AdapterIssue("BAD_FIELD_KEY", rid, f"{key!r}"))
            continue
        content = (system, sku, key, value)
        if rid in seen:
            if seen[rid] == content:
                out.duplicates += 1
                out.issues.append(AdapterIssue("DUPLICATE", rid, "re-delivered; ignored"))
            else:
                out.issues.append(
                    AdapterIssue("RECORD_ID_REUSED", rid, "same record_id, different content")
                )
            continue
        seen[rid] = content
        values = grouped.setdefault((sku, key), {})
        if system in values and values[system] != value:
            out.issues.append(
                AdapterIssue(
                    "SAME_SYSTEM_CONFLICT",
                    rid,
                    f"{system} gave {values[system]!r} and {value!r} for {sku}/{key}",
                )
            )
            values[system] = None  # marked; the group is refused below
            continue
        values[system] = value
    for (sku, key), values in sorted(grouped.items()):
        if any(v is None for v in values.values()):
            continue
        out.changes.append(
            ObservationsChange(
                type="observations",
                sku=sku,
                field_key=key,
                values={SourceSystem(k): v for k, v in values.items()},
            )
        )
    return out
