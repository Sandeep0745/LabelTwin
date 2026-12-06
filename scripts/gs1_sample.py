"""Render a sample GS1 DataMatrix (SYNTHETIC data) for an optional manual phone-scanner check.

Output: artifacts/gs1/sample.png. A scanner app should show
(01)00614141702015(17)281130(10)DEMO-LOT-001 (GTIN on GS1's example prefix 0614141).
"""

from pathlib import Path

from labeltwin.authoring.barcode import render_gs1_datamatrix
from labeltwin.verification.barcode import decode_gs1_datamatrix

OUT = Path(__file__).resolve().parents[1] / "artifacts" / "gs1" / "sample.png"


HRI = "(01)00614141702015(17)281130(10)DEMO-LOT-001"


def main() -> None:
    barcode = render_gs1_datamatrix(HRI, px_per_module=12)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(barcode.png)
    d = decode_gs1_datamatrix(barcode.png)
    print(f"wrote {OUT} ({barcode.modules[0]}x{barcode.modules[1]} modules)")
    print(f"self-check decode: {d.symbology_identifier} gs1={d.is_gs1} {d.elements}")


if __name__ == "__main__":
    main()
