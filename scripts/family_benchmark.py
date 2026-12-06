"""Exercise the production family search on fixed synthetic proof measurements."""

import json
from itertools import product

from labeltwin.domain.hashing import content_hash
from labeltwin_api.services.family_design import evaluate_family


def benchmark():
    rows = []
    # Vary original separation, alternative separation and alternative print defects.
    for original_gap, alternative_gap, blocked in product((0, 2, 4), (0, 2, 4), (False, True)):
        readings = {
            "A": (10, 6, False),
            "B": (10 + original_gap, 6 + original_gap / 2, False),
            "B2": (10 + alternative_gap, 6 + alternative_gap / 2, blocked),
        }
        expected = (
            "B" if original_gap >= 2 else "B2" if alternative_gap >= 2 and not blocked else None
        )
        originals = {
            s: dict(length_cm=20, lumen_count=1, french_size=g, pdf_hash=s)
            for s, g in (("A", 7), ("B", 9))
        }

        def measure(key, readings=readings):
            pt, ink, defect = readings[key]
            return dict(
                header_pt=pt, ink_height_pt=ink, blocking=["print defect"] if defect else []
            )

        actual = evaluate_family(
            originals,
            {"A": ("A",), "B": ("B", "B2")},
            {k: dict(pdf_hash=k) for k in readings},
            "B",
            measure,
        )
        ok = actual["layout"] == ({"A": "A", "B": expected} if expected else {}) and actual[
            "status"
        ] == ("RECOMMEND" if expected else "ESCALATE")
        rows.append(dict(inputs=readings, expected=expected, passed=ok, result=actual))
    return dict(
        suite_hash=content_hash([(r["inputs"], r["expected"]) for r in rows]),
        passed=sum(r["passed"] for r in rows),
        cases=rows,
    )


if __name__ == "__main__":
    result = benchmark()
    print(json.dumps(result, indent=2))
    raise SystemExit(int(result["passed"] != len(result["cases"])))
