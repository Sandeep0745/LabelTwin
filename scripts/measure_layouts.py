"""Text size of the standard layout and of the fixed layout search, per label (FR-67, benchmark.md
§17). No AI, no network, no database.

Usage:  uv run python scripts/measure_layouts.py

Every label of the family is planned from the data files with the four reviewed EU rules added,
laid out both ways and checked with the same fixed checks as in the app.
"""

from collections import Counter

from run_label_layout_live import make_checker

from labeltwin.rules.loader import load_dataset
from labeltwin.verification.layout_check import search


def main() -> int:
    sizes: Counter[tuple[str, str, str, float, float]] = Counter()
    refused = 0
    for v in load_dataset().family.variant_contexts():
        pack, market, lang = v["pack_level"], v["market"], v["language"]
        checker = make_checker(f"{v['sku']}:{pack}:{market}-{lang}")
        standard, found = checker.standard(), search(checker.plan, checker.template)
        if standard.rendered is None or found is None:
            raise SystemExit(f"{v}: no layout")
        best = checker.check(found, standard)
        refused += not best.accepted
        after = best.rendered.layout.font_size if best.rendered else 0.0
        sizes[pack, market, lang, standard.rendered.layout.font_size, after] += 1
    print("pack   market  language  labels  standard pt  fixed search pt")
    for (pack, market, lang, before, after), n in sorted(sizes.items()):
        print(f"{pack:6} {market:7} {lang:9} {n:6}  {before:11g}  {after:15g}")
    print(f"refused by the fixed checks: {refused}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
