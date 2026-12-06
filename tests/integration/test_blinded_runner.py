"""Blinded AODCL runner and scorer, offline (review fix 3). No network: every model response here
is a TEST INPUT written in this file to exercise the scorer, never a model output."""

import json
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from labeltwin.ai.blinded import FrozenFileChanged, load_cases, score, summarise
from labeltwin.ai.corpus import CORPUS_DIR, load_corpus, retrieve
from labeltwin.ai.pipeline import run_task
from labeltwin.ai.provider import ProviderResult
from labeltwin.rules.loader import load_dataset
from labeltwin_api.config import REPO_ROOT

sys.path.insert(0, str(REPO_ROOT / "scripts"))
import run_blinded_ai as runner  # noqa: E402


@pytest.fixture
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_a: Any, **_k: Any) -> None:
        raise AssertionError("network access attempted")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


class Scripted:
    """Returns a fixed TEST INPUT per case id (labelled FIXTURE, never LIVE)."""

    def __init__(self, responses: dict[str, str]) -> None:
        self.responses = responses

    def propose(self, task_id: str, prompt: str) -> ProviderResult:
        return ProviderResult(self.responses[task_id], "FIXTURE", "test input", None)


def candidate(case_id: str, doc_id: str, clause_start: str, dsl: dict[str, Any]) -> str:
    docs = load_corpus()
    doc = docs[doc_id]
    case = next(c for c in load_cases() if c.id == case_id)
    passage = next(
        p for p in retrieve(case.task.change_summary, [doc]) if p.text.startswith(clause_start)
    )
    return json.dumps(
        {
            "schema_version": "aodcl-candidate-1",
            "candidate_id": f"cand-{case_id.lower()}",
            "source_snapshot_sha256": doc.sha256,
            "retrieved_spans": [
                {
                    "document_id": doc.id,
                    "start": passage.start,
                    "end": passage.end,
                    "quoted_text": passage.text,
                }
            ],
            "action": "ADD",
            "element_key": "TEST_ELEMENT",
            "element_type": "text",
            "applicability_dsl": dsl,
            "required_fact_keys": [],
            "fixture_proposals": [
                {
                    "scenario": "positive",
                    "facts": {"custom_made_device": True},
                    "context": {"market": "EU", "pack_level": "unit"},
                    "expected": "REQUIRED",
                },
                {
                    "scenario": "negative",
                    "facts": {"custom_made_device": True},
                    "context": {"market": "US", "pack_level": "unit"},
                    "expected": "NOT_APPLICABLE",
                },
            ],
            "rationale": "TEST INPUT",
            "abstain": False,
            "confidence_is_not_calibrated": True,
            "approval_state": "UNAPPROVED",
        }
    )


EU = {"context": "market", "eq": "EU"}


def run_one(case_id: str, response: str) -> Any:
    docs, ds = load_corpus(), load_dataset()
    case = next(c for c in load_cases() if c.id == case_id)
    report = run_task(
        case.task, docs, Scripted({case_id: response}), set(ds.family.fact_vocabulary)
    )
    return score(case, report, docs, runner.product_units(ds))


def test_frozen_cases_load_and_a_changed_file_is_refused(tmp_path: Path) -> None:
    cases = load_cases()
    assert [c.id for c in cases] == [f"BL-{i:02d}" for i in range(1, 11)]
    copy = tmp_path / "corpus"
    shutil.copytree(CORPUS_DIR, copy)
    text = (copy / "blinded_v1.yaml").read_text(encoding="utf-8")
    (copy / "blinded_v1.yaml").write_text(text.replace("REQUIRED", "NOT_APPLICABLE", 1), "utf-8")
    with pytest.raises(FrozenFileChanged):
        load_cases(copy)


def test_correct_supported_proposal_scores_correct(no_network: None) -> None:
    s = run_one("BL-01", candidate("BL-01", "MDR-ANNEX-I-23.2", "(c) the name", EU))
    assert (s.decision, s.verdict) == ("NEEDS_REVIEW", "CORRECT"), s.as_dict()
    assert s.checks["applies_to_demo_product"] == {"EU": "REQUIRED", "US": "NOT_APPLICABLE"}


def test_wrong_clause_or_scope_is_only_partly_correct(no_network: None) -> None:
    """Quoting 23.2(d) for the 23.2(c) case passes the gates but is not the expected clause."""
    s = run_one("BL-01", candidate("BL-01", "MDR-ANNEX-I-23.2", "(d) if the manufacturer", EU))
    assert (s.decision, s.verdict) == ("NEEDS_REVIEW", "PARTLY_CORRECT")
    assert s.checks["clause_ok"] is False


def test_conditional_case_needs_the_condition(no_network: None) -> None:
    """BL-04: an unconditional EU rule would wrongly make this product REQUIRED."""
    plain = run_one("BL-04", candidate("BL-04", "MDR-ANNEX-I-23.2", "(p) if the device", EU))
    assert plain.verdict == "PARTLY_CORRECT"
    conditioned = {"all": [EU, {"fact": "custom_made_device", "eq": True}]}
    ok = run_one("BL-04", candidate("BL-04", "MDR-ANNEX-I-23.2", "(p) if the device", conditioned))
    assert ok.verdict == "CORRECT", ok.as_dict()


def test_unsupported_proposal_that_passes_the_gates_is_the_worst_error(
    no_network: None,
) -> None:
    """BL-08: a well-formed CE-marking candidate offered for a latex question."""
    s = run_one("BL-08", candidate("BL-08", "MDR-ARTICLE-20", "Article 20", EU))
    assert s.verdict == "UNSUPPORTED_PROPOSAL_PASSED"


def test_offline_run_writes_a_labelled_folder_and_never_overwrites(
    no_network: None, tmp_path: Path
) -> None:
    out = runner.run(runner.NullProvider(), "NULL", None, tmp_path)
    summary = json.loads((out / "scores.json").read_text(encoding="utf-8"))
    assert summary["label"].startswith("NO MODEL CALLED")
    counts = summarise([runner_score(s) for s in summary["scores"]])
    assert counts["supported"]["MISS"] == 4  # the null provider abstains: no proposal
    assert counts["insufficient"]["CORRECT"] == 3 and counts["irrelevant"]["CORRECT"] == 3
    assert sorted(p.name for p in (out / "raw").iterdir()) == [
        f"BL-{i:02d}.txt" for i in range(1, 11)
    ]
    assert "RECORDED LIVE OUTPUT" not in (out / "summary.md").read_text(encoding="utf-8")


def runner_score(d: dict[str, Any]) -> Any:
    from labeltwin.ai.blinded import Score

    return Score(**d)


def test_live_mode_is_refused_while_ai_is_off(tmp_path: Path) -> None:
    """The settings switches decide: with AI_REQUESTS_ENABLED false nothing is sent."""
    env = {**os.environ, "AI_REQUESTS_ENABLED": "false", "AI_DAILY_CALL_CAP": "0"}
    r = subprocess.run(  # noqa: S603  (fixed argument list)
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "run_blinded_ai.py"),
            "--live",
            "--out",
            str(tmp_path),
        ],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert r.returncode != 0 and "Refused (--live)" in r.stderr + r.stdout
    assert not any(tmp_path.iterdir())


def test_prompt_dsl_examples_are_valid_and_posthoc_runs_are_labelled(
    no_network: None, tmp_path: Path
) -> None:
    """prompt-3's valid examples parse with the real DSL parser; its invalid ones do not."""
    from labeltwin.ai.pipeline import SYSTEM
    from labeltwin.rules.dsl import parse_predicate

    good = '{"all": [{"context": "market", "eq": "EU"}, {"fact": "sterile", "eq": true}]}'
    assert good in SYSTEM
    parse_predicate(json.loads(good))
    for bad in ('{"context": {"market": "EU"}}', '{"fact": {"sterile": true}}'):
        assert bad in SYSTEM
        with pytest.raises(Exception):  # noqa: B017  (any parse error is the point)
            parse_predicate(json.loads(bad))
    out = runner.run(runner.NullProvider(), "NULL", None, tmp_path, posthoc=True)
    assert out.name.endswith("-POSTHOC")
    assert "POST-HOC" in (out / "summary.md").read_text(encoding="utf-8")
