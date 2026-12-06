"""Print the fact -> rule -> required-output chain for one label element (gate G0).

Example:
  uv run python scripts/trace_element.py --sku CVC-7020-20-3L --market US \\
      --pack shelf --element UDI_DI
"""

import argparse
import sys

from labeltwin.rules.loader import load_dataset
from labeltwin.rules.schema import lifecycle_status, run_fixtures
from labeltwin.rules.trace import trace_element


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--sku", required=True)
    p.add_argument("--revision", default="C")
    p.add_argument("--market", required=True, choices=["US", "EU"])
    p.add_argument("--pack", required=True, choices=["unit", "shelf"])
    p.add_argument("--lang", default="en")
    p.add_argument("--element", required=True, help="e.g. UDI_DI, RX_STATEMENT, CE_MARK")
    a = p.parse_args()

    ds = load_dataset()
    t = trace_element(
        ds,
        sku=a.sku,
        revision=a.revision,
        market=a.market,
        pack_level=a.pack,
        language=a.lang,
        element_key=a.element,
    )
    print(f"Context: {t.context}  revision {t.revision}")
    if not t.links:
        print(f"{a.element} is NOT required by any encoded rule in this context.")
        print("(That means 'not required by our listed rules', never 'not required by law'.)")
    for link in t.links:
        r, ob = link.rule, link.obligation
        fixtures_ok = all(actual == f.expected for f, actual in run_fixtures(r))
        print("\nFACTS")
        for f in link.facts:
            print(f"  {f.key} = {f.value!r} [{f.resolution}]   <- {f.source_ref}")
        print("RULE")
        print(f"  {r.key}  {r.title}")
        print(f"  outcome {link.outcome.value}; status {lifecycle_status(r, fixtures_ok).value}")
        verified = "VERIFIED" if r.source.is_verified else "NOT VERIFIED"
        print(f"  cites {r.source.citation} [{verified}]")
        if ob.justification.exemption_ids:
            print(f"  exemptions triggered: {ob.justification.exemption_ids} -> RA judgment")
        print("REQUIRED OUTPUT")
        print(f"  {ob.element_key} ({ob.element_type}) = {ob.required_value!r}")
        print(f"  via {ob.value_source}; constraint {ob.constraint}; severity {ob.severity.value}")
    for key in t.undecided_rules:
        print(f"\nUNKNOWN: {key} could not decide applicability (missing fact) -> review")
    return 0


if __name__ == "__main__":
    sys.exit(main())
