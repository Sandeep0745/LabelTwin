"""A label layout as a small set of allowed choices (FR-67, ADR-039).

A layout says only WHERE the planned elements go: which column, in which order, where the
barcode sits, which elements stand at the bottom of their column, and which (at most three) are
emphasised: bold and EMPHASIS_PT larger, never smaller. It has no text, no coordinates and no
symbol, so nothing in it can change what the label says. The header (DEVICE_IDENTIFICATION) is
always first and full width: its size is decided by the family design review (ADR-026), never
here. Without a layout, a label is drawn exactly as before.
"""

from typing import Literal, Self, get_args

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SerializerFunctionWrapHandler,
    model_serializer,
    model_validator,
)

HEADER_KEY = "DEVICE_IDENTIFICATION"
ColumnPercent = Literal[40, 45, 50, 55, 60]
BarcodePlace = Literal["bottom_left", "bottom_right", "second_column"]
COLUMN_PERCENTS: tuple[ColumnPercent, ...] = get_args(ColumnPercent)
BARCODE_PLACES: tuple[BarcodePlace, ...] = get_args(BarcodePlace)
EMPHASIS_PT = 2.0  # how much larger an emphasised element is printed
MAX_EMPHASIS = 3


class LayoutSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    columns: tuple[tuple[str, ...], ...] = Field(min_length=1, max_length=2)
    first_column_percent: ColumnPercent | None = None
    barcode: BarcodePlace = "bottom_left"
    # Phase 2 (ADR-051): printed bold and larger; standing at the bottom of their column.
    emphasis: tuple[str, ...] = Field(default=(), max_length=MAX_EMPHASIS)
    bottom: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        two = len(self.columns) == 2
        # A second column may hold only the barcode (ADR-044); every other column needs elements.
        barcode_only = two and self.barcode == "second_column"
        if not self.columns[0] or (two and not self.columns[1] and not barcode_only):
            raise ValueError("a column is empty")
        if two != (self.first_column_percent is not None):
            raise ValueError("first_column_percent is given for two columns, and only then")
        if self.barcode == "second_column" and not two:
            raise ValueError("barcode 'second_column' needs two columns")
        for name, keys in (("emphasis", self.emphasis), ("bottom", self.bottom)):
            if len(set(keys)) != len(keys):
                raise ValueError(f"an element is named twice in {name}")
        return self

    @model_serializer(mode="wrap")
    def _without_empty_choices(self, handler: SerializerFunctionWrapHandler) -> dict[str, object]:
        """A layout without the phase 2 choices is stored and hashed exactly as before."""
        data: dict[str, object] = handler(self)
        for name in ("emphasis", "bottom"):
            if not data.get(name):
                data.pop(name, None)
        return data

    def keys(self) -> list[str]:
        return [k for column in self.columns for k in column]
