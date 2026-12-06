"""Validate a Stage 1 JSON record, export its schema, or import a verified Studio release."""

import argparse
import json
from pathlib import Path

from labeltwin.domain.perception import (
    Artwork,
    DatasetSplit,
    Decision,
    Family,
    Features,
    ModelArtifact,
    Observation,
    RiskPolicy,
)
from labeltwin.evidence.study import release_stimuli

RECORDS = {
    cls.__name__: cls
    for cls in (Family, Features, Observation, DatasetSplit, ModelArtifact, RiskPolicy, Decision)
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("schema").add_argument("kind", choices=RECORDS)
    validate = commands.add_parser("validate")
    validate.add_argument("kind", choices=RECORDS)
    validate.add_argument("file", type=Path)
    commands.add_parser("family-from-release").add_argument("file", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "schema":
            print(json.dumps(RECORDS[args.kind].model_json_schema(), indent=2))
        elif args.command == "validate":
            print(RECORDS[args.kind].model_validate_json(args.file.read_bytes()).digest())
        else:
            binding, _ = release_stimuli(args.file)
            artwork = tuple(
                Artwork(**{k: proof[k] for k in Artwork.model_fields})
                for _, proof in sorted(binding["family_layout"].items())
            )
            family = Family(
                schema_version="1",
                family_id=binding["family"],
                release_hash=binding["release_sha256"],
                artwork=artwork,
            )
            print(family.model_dump_json(indent=2))
    except (OSError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    main()
