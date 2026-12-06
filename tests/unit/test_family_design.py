"""Rendered counterexamples must eliminate only the offending proof combination."""

import pytest

from labeltwin_api.services import family_design as design


@pytest.mark.parametrize(
    "limit,iterations,status",
    [(8, 8, "VERIFIED"), (3, 8, "SEARCH_SPACE_LIMIT"), (8, 1, "ITERATION_LIMIT")],
)
def test_measured_counterexample_and_bounds(monkeypatch, limit, iterations, status):
    monkeypatch.setattr(design, "LIMIT", limit)
    monkeypatch.setattr(design, "MAX_ITERATIONS", iterations)
    originals = {
        s: dict(length_cm=20, lumen_count=1, french_size=g, pdf_hash=s)
        for s, g in [("A", 7), ("B", 9)]
    }
    keys = {"A": ("A", "A2"), "B": ("B", "B2")}
    proofs = {k: dict(pdf_hash=k) for choices in keys.values() for k in choices}
    # Nominal 10/13 pt passes, but the rasterized ink heights coincide.
    readings = {"A": (10, 7), "B": (13, 7), "A2": (15, 10), "B2": (15, 10)}

    def measure(key):
        pt, ink = readings[key]
        return dict(blocking=[], header_pt=pt, ink_height_pt=ink)

    result = design.evaluate_family(originals, keys, proofs, "B", measure)
    group = result["groups"][0]
    assert group["status"] == status
    if status == "VERIFIED":
        assert result["layout"] == {"A": "A", "B": "B2"} and result["reopened"] == []
        assert group["alternatives"][0]["exclusions"] == [["A", "B"]]
    else:
        assert result["status"] == "ESCALATE" and result["layout"] == {}
