"""Freeze a blinded AODCL case file BEFORE any live run (fix 5, 7 Dec 2026).

Records the file's sha256, the hashes of the corpus documents it cites, and who prepared it in
data/ai_corpus/BLINDED_FROZEN.json. Refuses if the file still has TO_FILL_BY_PREPARER, cites an
unknown corpus document, or was already frozen (a frozen file is never re-frozen: a change after
outputs are seen makes the run POST-HOC, benchmark.md §12).

Usage: uv run python scripts/freeze_blinded_cases.py blinded_v2.yaml
"""

import json
import sys
from collections import Counter
from datetime import UTC, datetime

import yaml

from labeltwin.ai.blinded import FREEZE_FILE
from labeltwin.ai.corpus import CORPUS_DIR, load_corpus
from labeltwin.domain.hashing import sha256_hex

PLACEHOLDER = "TO_FILL_BY_PREPARER"


def freeze(name: str) -> dict[str, object]:
    path = CORPUS_DIR / name
    raw = path.read_bytes()
    if PLACEHOLDER.encode() in raw:
        raise SystemExit(f"Refused: {name} still contains {PLACEHOLDER}")
    data = yaml.safe_load(raw.decode("utf-8"))
    frozen_path = CORPUS_DIR / FREEZE_FILE
    frozen = json.loads(frozen_path.read_text(encoding="utf-8"))
    if name in frozen:
        raise SystemExit(f"Refused: {name} is already frozen ({frozen[name]['sha256']})")
    docs = load_corpus()
    cited = sorted({c for case in data["cases"] for c in case["corpus"]})
    unknown = [c for c in cited if c not in docs]
    if unknown:
        raise SystemExit(f"Refused: unknown corpus document(s) {unknown}")
    entry = {
        "sha256": f"sha256:{sha256_hex(raw)}",
        "frozen_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "frozen_before": "any live model call on these cases",
        "author": f"{data['prepared_by']} (reviewer_kind {data.get('reviewer_kind', '?')})",
        "cases": len(data["cases"]),
        "categories": dict(Counter(c["category"] for c in data["cases"])),
        "corpus_sha256": {c: docs[c].sha256 for c in cited},
    }
    frozen[name] = entry
    frozen_path.write_text(json.dumps(frozen, indent=2) + "\n", encoding="utf-8", newline="\n")
    return entry


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    print(json.dumps(freeze(sys.argv[1]), indent=2))
