"""Schematic symbol images (ADR-022): one distinct, deterministic pattern per symbol key.

The real ISO 15223-1 / ASTM F2503 artwork is licensed and not included, so each symbol is drawn as
a placeholder: a dashed 4 mm box holding a 4 x 4 grid of filled cells derived from the symbol key.
The pattern is drawn with vector shapes, never text, so the verifier can only read it from the
rendered pixels; a wrong image under the correct caption is therefore detectable (review fix 2).

Geometry is shared by the renderer, the verifier and the fault injector. Coordinates are PDF
points with a top-left origin, like the layout manifest.
"""

import hashlib
from collections.abc import Iterable

MM = 72 / 25.4
SYMBOL_BOX_MM = 4.0
GRID = 4
_INSET = 1.2  # pt between the dashed box and the grid
_CELL_MARGIN = 0.3  # pt of white around each filled cell

Cell = tuple[int, int]  # (row, col)
Rect = tuple[float, float, float, float]  # x0, top, x1, bottom


def symbol_pattern(symbol_key: str) -> frozenset[Cell]:
    """Filled cells for a symbol: 16 bits of sha256 of the key (never empty)."""
    digest = hashlib.sha256(f"labeltwin-symbol:{symbol_key}".encode()).digest()
    bits = int.from_bytes(digest[:2], "big") or 1
    return frozenset((i // GRID, i % GRID) for i in range(GRID * GRID) if bits >> i & 1)


def box_size() -> float:
    return SYMBOL_BOX_MM * MM


def grid_rect(x0: float, top: float) -> Rect:
    """The area inside the dashed box that holds the pattern."""
    size = box_size()
    return (x0 + _INSET, top + _INSET, x0 + size - _INSET, top + size - _INSET)


def cell_rect(x0: float, top: float, cell: Cell, margin: float = _CELL_MARGIN) -> Rect:
    gx0, gtop, gx1, _ = grid_rect(x0, top)
    step = (gx1 - gx0) / GRID
    row, col = cell
    return (
        gx0 + col * step + margin,
        gtop + row * step + margin,
        gx0 + (col + 1) * step - margin,
        gtop + (row + 1) * step - margin,
    )


def all_cells() -> list[Cell]:
    return [(r, c) for r in range(GRID) for c in range(GRID)]


def identify(cells: frozenset[Cell], keys: Iterable[str]) -> str | None:
    """Which known symbol a read pattern is, if any (for the finding's message)."""
    return next((k for k in sorted(keys) if symbol_pattern(k) == cells), None)
