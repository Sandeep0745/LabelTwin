"""Feature contract for the saved array-choice model."""

from typing import Any

from labeltwin.domain.perception import Features

MODEL = "array-choice-laplace-v1"
COLUMNS = [
    "wrong_choice",
    "text_similarity",
    "min_delta_e00_div100",
    "position_distance",
    "image_rgb_rms",
    "font_gap_div10",
    "min_contrast_div21",
    "dim",
    "glare",
]


def pair_vector(
    pair: dict[str, Any], left: Features, right: Features, lighting: str
) -> list[float]:
    return [
        1,
        pair["text_similarity"],
        pair["min_delta_e00"] / 100,
        pair["position_distance"],
        pair["image_rgb_rms"],
        abs(left.values["font_pt"] - right.values["font_pt"]) / 10,
        min(left.values["contrast_ratio"], right.values["contrast_ratio"]) / 21,
        int(lighting == "dim"),
        int(lighting == "glare"),
    ]
