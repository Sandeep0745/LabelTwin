"""Load and cross-validate the demo dataset (FR-15). Every reference between files is checked here
(facts, phrases per label language, symbols, sources, templates, baseline coverage), so a typo
fails loudly at load time instead of silently producing a missing obligation later."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from labeltwin.domain.catalog import (
    BaselineLabels,
    LabelTemplate,
    PhraseLibrary,
    ProductFamily,
    SourceRegister,
)
from labeltwin.domain.hashing import bytes_hash
from labeltwin.rules.schema import Rule, run_fixtures

DATA_DIR = Path(__file__).resolve().parents[3] / "data"
FAMILY_FILE = "synthetic_products/cvc-7020.yaml"
LIBRARY_FILE = "approved_demo_phrases/library.yaml"
SOURCES_FILE = "curated_rules/sources.yaml"
RULES_DIR = "curated_rules/rules"
# ADR-023, ADR-038: reviewed rules that are NOT active; they enter only through a change.
PROPOSED_DIR = "curated_rules/proposed"
TEMPLATES_DIR = "templates"
BASELINE_FILE = "baseline_labels/revision_c.yaml"


class DatasetError(ValueError):
    pass


class _StrictSafeLoader(yaml.SafeLoader):
    """SafeLoader that rejects duplicate mapping keys. PyYAML otherwise keeps the LAST value
    silently, so an appended second `review:` block could fake an approval."""


def _no_duplicate_keys(loader: yaml.SafeLoader, node: yaml.MappingNode) -> dict[Any, Any]:
    seen: set[Any] = set()
    for key_node, _ in node.value:
        key = loader.construct_object(key_node)
        if key in seen:
            raise yaml.constructor.ConstructorError(
                None, None, f"duplicate key {key!r}", key_node.start_mark
            )
        seen.add(key)
    return loader.construct_mapping(node)


_StrictSafeLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _no_duplicate_keys
)


def load_yaml(path: Path) -> Any:
    """Safe loading only (never instantiates Python objects; CLAUDE.md §4), and duplicate keys
    are an error."""
    with path.open(encoding="utf-8") as fh:
        return yaml.load(fh, Loader=_StrictSafeLoader)  # noqa: S506  (safe subclass)


def file_hash(path: Path) -> str:
    return bytes_hash(path.read_bytes())


@dataclass(frozen=True)
class Dataset:
    root: Path
    family: ProductFamily
    library: PhraseLibrary
    sources: SourceRegister
    templates: dict[str, LabelTemplate]  # by pack level
    baseline: BaselineLabels
    rules: list[Rule]
    rule_files: dict[str, Path]

    def rule(self, rule_id: str, version: str | None = None) -> Rule:
        return next(r for r in self.rules if r.id == rule_id and version in (None, r.version))

    def relative(self, path: Path) -> str:
        return path.relative_to(self.root.parent).as_posix()


def _parse(model: type[Any], path: Path) -> Any:
    try:
        return model.model_validate(load_yaml(path))
    except Exception as exc:  # pydantic and YAML errors alike, reported with the file name
        raise DatasetError(f"{path.name}: {exc}") from exc


def load_rules(rules_dir: Path) -> tuple[list[Rule], dict[str, Path]]:
    rules: list[Rule] = []
    files: dict[str, Path] = {}
    for path in sorted(rules_dir.glob("*.yaml")):
        rule = _parse(Rule, path)
        if rule.key in files:
            raise DatasetError(
                f"{path.name}: duplicate rule {rule.key} (also {files[rule.key].name})"
            )
        rules.append(rule)
        files[rule.key] = path
    return rules, files


def cross_validate(ds: Dataset) -> list[str]:
    """Return every consistency problem (an empty list means the dataset is consistent)."""
    problems: list[str] = []
    vocab = ds.family.all_vocabulary
    rule_keys = {r.key for r in ds.rules}
    languages = {m.jurisdiction.value: m.languages for m in ds.family.markets}

    for src in ds.sources.sources:
        if src.local_snapshot and not (ds.root.parent / src.local_snapshot).exists():
            problems.append(f"source {src.id}: local_snapshot {src.local_snapshot} missing")

    def check_phrase(where: str, key: str, langs: list[str]) -> None:
        phrase = ds.library.phrase(key)
        if phrase is None:
            problems.append(f"{where}: unknown phrase {key}")
            return
        for lang in langs:
            if lang not in phrase.translations:
                problems.append(f"{where}: phrase {key} has no {lang!r} text")

    for rule in ds.rules:
        where = rule.key
        problems.extend(_check_evidence(ds, rule))
        if ds.sources.get(rule.source.document_id) is None:
            problems.append(f"{where}: unknown source document {rule.source.document_id}")
        for fact in sorted(rule.facts_used()):
            if fact not in vocab:
                problems.append(f"{where}: fact {fact!r} is not in the product fact vocabulary")
        for fixture in rule.fixtures:
            for fact in fixture.facts:
                if fact not in vocab:
                    problems.append(f"{where} fixture {fixture.name!r}: unknown fact {fact!r}")
        for ob in rule.obligations:
            if ob.required_phrase:
                check_phrase(where, ob.required_phrase, languages.get(rule.jurisdiction.value, []))
            if ob.required_symbol and ds.library.symbol(ob.required_symbol) is None:
                problems.append(f"{where}: unknown symbol {ob.required_symbol}")
        for fixture, actual in run_fixtures(rule):
            if actual != fixture.expected:
                problems.append(
                    f"{where}: fixture {fixture.name!r} expected {fixture.expected}, got {actual}"
                )

    for level in {p.level.value for s in ds.family.skus for p in s.pack_levels}:
        if level not in ds.templates:
            problems.append(f"no label template for pack level {level!r}")

    for label_set in ds.baseline.label_sets:
        where = f"baseline {label_set.id}"
        for el in label_set.elements:
            ref = el.value
            if ref.fact and ref.fact not in vocab:
                problems.append(f"{where} {el.key}: unknown fact {ref.fact!r}")
            if ref.phrase:
                check_phrase(f"{where} {el.key}", ref.phrase, label_set.languages)
            if ref.symbol and ds.library.symbol(ref.symbol) is None:
                problems.append(f"{where} {el.key}: unknown symbol {ref.symbol}")
            for fact in el.linked_facts:
                if fact not in vocab:
                    problems.append(f"{where} {el.key}: unknown linked fact {fact!r}")
            for rk in el.justified_by:
                if rk not in rule_keys:
                    problems.append(f"{where} {el.key}: justified_by unknown rule {rk}")

    for ctx in ds.family.variant_contexts():
        n = len(ds.baseline.set_for(ctx["market"], ctx["pack_level"], ctx["language"]))
        if n != 1:
            problems.append(
                f"baseline: variant {ctx} is covered by {n} label sets (need exactly 1)"
            )
    return problems


def _check_evidence(ds: Dataset, rule: Rule) -> list[str]:
    """A verified rule must point at saved official text: 'path#key[,key...]'."""
    if not rule.source.is_verified:
        return []
    ref = rule.source.evidence_ref
    if not ref or "#" not in ref:
        return [f"{rule.key}: verified but evidence_ref is missing or malformed"]
    rel, keys = ref.split("#", 1)
    path = ds.root.parent / rel
    if not path.exists():
        return [f"{rule.key}: evidence file {rel} not found"]
    excerpts = json.loads(path.read_text(encoding="utf-8")).get("excerpts", {})
    return [
        f"{rule.key}: evidence excerpt {k!r} not in {rel}"
        for k in keys.split(",")
        if k.strip() not in excerpts
    ]


def load_dataset(root: Path = DATA_DIR, *, strict: bool = True) -> Dataset:
    family = _parse(ProductFamily, root / FAMILY_FILE)
    library = _parse(PhraseLibrary, root / LIBRARY_FILE)
    sources = _parse(SourceRegister, root / SOURCES_FILE)
    baseline = _parse(BaselineLabels, root / BASELINE_FILE)
    templates: dict[str, LabelTemplate] = {}
    for path in sorted((root / TEMPLATES_DIR).glob("*.yaml")):
        template = _parse(LabelTemplate, path)
        if template.pack_level.value in templates:
            raise DatasetError(f"{path.name}: second template for {template.pack_level.value}")
        templates[template.pack_level.value] = template
    rules, files = load_rules(root / RULES_DIR)
    ds = Dataset(
        root=root,
        family=family,
        library=library,
        sources=sources,
        templates=templates,
        baseline=baseline,
        rules=rules,
        rule_files=files,
    )
    if strict:
        problems = cross_validate(ds)
        if problems:
            raise DatasetError("dataset is inconsistent:\n  - " + "\n  - ".join(problems))
    return ds


def proposed_rule_files(root: Path = DATA_DIR) -> list[str]:
    return sorted(p.name for p in (root / PROPOSED_DIR).glob("*.yaml"))


def load_proposed_rule(file_name: str, root: Path = DATA_DIR) -> Rule:
    """A reviewed rule from curated_rules/proposed/ (ADR-023). Refuses an unsafe file name, an
    incomplete review (unverified citation, no approver, not activated) and failing fixtures.
    Whether the rule fits the product (fact vocabulary, phrases) is checked by the caller."""
    if (
        not file_name.endswith(".yaml")
        or "/" in file_name
        or "\\" in file_name
        or ".." in file_name
    ):
        raise DatasetError(f"not a proposed rule file name: {file_name!r}")
    path = root / PROPOSED_DIR / file_name
    if not path.is_file():
        raise DatasetError(f"no proposed rule {file_name!r}")
    rule: Rule = _parse(Rule, path)
    problems = []
    if not rule.source.is_verified:
        problems.append("citation not verified")
    if not (rule.review.approved_by and rule.review.activated):
        problems.append("rule review not complete (approved_by and activated)")
    problems += [
        f"fixture {f.name!r} expected {f.expected}, got {actual}"
        for f, actual in run_fixtures(rule)
        if actual != f.expected
    ]
    if problems:
        raise DatasetError(f"{file_name}: " + "; ".join(problems))
    return rule
