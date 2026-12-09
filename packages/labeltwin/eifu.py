"""Electronic instructions for use, checked against Implementing Regulation (EU) 2025/1234
(scorecard phase 3, ADR-056). Pure: no database, no network.

Only what the saved amending text states is encoded (data/sources/eu-impl-2025-1234.json):
  Art. 3(1) electronic IFU is allowed for devices intended for professional users;
  Art. 3(2) where lay use is reasonably foreseeable, the IFU for lay persons must be paper;
  Art. 7(3) the manufacturer gives the eIFU's internet address to the UDI database.
Implementing Regulation 2021/2226 itself is not saved, so its other requirements (website
availability, retention periods, the paper copy on request) are NOT checked here.
Findings use the label vocabulary: UNMET (a duty not met), UNKNOWN (a choice nobody has made).
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from labeltwin.rules.loader import DATA_DIR, load_yaml

EIFU = DATA_DIR / "ifu" / "eifu.yaml"
SOURCE = "EU-IMPL-2025-1234"


@dataclass(frozen=True)
class Finding:
    status: str  # UNMET | UNKNOWN
    clause: str
    message: str


def load_eifu(path: Path = EIFU) -> dict[str, Any]:
    config: dict[str, Any] = load_yaml(path)
    return config


def check(config: dict[str, Any]) -> list[Finding]:
    form = config.get("ifu_form")
    if form == "paper":
        return []  # paper IFU is always allowed; nothing in the amendment applies
    if form != "electronic":
        return [Finding("UNKNOWN", "Art. 3", "ifu_form is not decided (paper or electronic)")]
    out: list[Finding] = []
    users = set(config.get("intended_users") or [])
    lay_foreseeable = config.get("lay_use_foreseeable")
    if not users:
        out.append(Finding("UNKNOWN", "Art. 3(1)", "intended users are not stated"))
    elif users != {"professional"}:
        out.append(
            Finding("UNMET", "Art. 3(1)", "electronic IFU is only allowed for professional users")
        )
    elif lay_foreseeable is None:
        out.append(Finding("UNKNOWN", "Art. 3(2)", "nobody has said if lay use is foreseeable"))
    elif lay_foreseeable:
        out.append(
            Finding(
                "UNMET", "Art. 3(2)", "lay use is foreseeable: the IFU for lay persons is paper"
            )
        )
    if not config.get("ifu_url"):
        out.append(Finding("UNMET", "Art. 7(3)", "no internet address to give to the UDI database"))
    return out
