import json

import pytest
from pydantic import ValidationError

from labeltwin.domain.perception import DatasetSplit, Observation

HASH = "sha256:" + "0" * 64
TRIAL = {
    "schema_version": "1",
    "run_id": "run",
    "trial_id": "1",
    "participant_id": "p1",
    "origin": "simulation",
    "phase": "practice",
    "family_hash": HASH,
    "condition": "designer",
    "lighting": "bright",
    "task": "pick",
    "target_sku": "S1",
    "presented": [{"sku": "S1", "variant_id": "V1", "pdf_hash": HASH}],
    "outcome": "answered",
    "selected_index": 0,
    "elapsed_ms": 100,
}


def test_trial_roundtrip():
    trial = Observation.model_validate_json(json.dumps(TRIAL))
    assert Observation.model_validate_json(trial.model_dump_json()).digest() == trial.digest()


@pytest.mark.parametrize(
    "changes",
    [
        {"schema_version": "2"},
        {"family_hash": "wrong"},
        {"selected_index": 1},
        {"task": "verify"},
        {"outcome": "timeout"},
        {"elapsed_ms": None},
        {"target_sku": "absent"},
    ],
)
def test_invalid_trial(changes):
    with pytest.raises(ValidationError):
        Observation.model_validate_json(json.dumps(TRIAL | changes))


def test_split_rejects_training_family_in_holdout():
    with pytest.raises(ValidationError, match="across splits"):
        DatasetSplit(
            schema_version="1",
            observations_hash=HASH,
            training_families=("A", "B"),
            held_out_families=("B",),
        )
