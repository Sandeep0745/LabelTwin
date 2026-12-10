"""Coverage gaps M-11 closed through the governed path (ADR-023), 7 Dec 2026.

Four reviewed (ai_provisional, backlog H-13) rules sit in curated_rules/proposed/ and are NOT
active: EU-USE-BY-DATE (MDR Annex I 23.2(i)), US-DATE-FORMAT (21 CFR 801.18(a), presence is demo
policy), EU-AUTHORISED-REP (23.2(d)) and EU-MD-INDICATION (23.2(q)). Each enters only through a
rule_add change; the active rule set, and so the frozen Phase 7 benchmark, never changes.

Expected counts come from the product facts, not from compiler output: the CVC-7020 family has
4 SKUs x 2 pack levels; US labels are English only (8 variants); EU labels are EN/DE/FR (24
variants). Every SKU has a use-by date, is in package form, and its fictional manufacturer is in
India (outside the Union).
"""

import base64
import re
from typing import Any

import pymupdf
import pytest
import yaml

from labeltwin.compiler.model import RuleSet
from labeltwin.rules.loader import DATA_DIR, load_dataset, load_proposed_rule
from labeltwin.rules.schema import Rule
from tests.conftest import idem
from tests.integration.conftest import Env
from tests.integration.test_governance_api import approve_siblings, release, sign

EU_UNIT_DE = "CVC-7020-15-3L:unit:EU-de"
US_UNIT = "CVC-7020-20-1L:unit:US-en"
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

CASES = [
    ("eu-use-by-date.yaml", "EU-USE-BY-DATE@1.0", ":EU-", 24, {"USE_BY_DATE"}),
    ("us-date-format.yaml", "US-DATE-FORMAT@1.0", ":US-", 8, {"USE_BY_DATE"}),
    (
        "eu-authorised-rep.yaml",
        "EU-AUTHORISED-REP@1.0",
        ":EU-",
        24,
        {"AUTHORISED_REP_NAME", "AUTHORISED_REP_ADDRESS"},
    ),
    ("eu-md-indication.yaml", "EU-MD-INDICATION@1.0", ":EU-", 24, {"MEDICAL_DEVICE_INDICATION"}),
    # Phase 3 (ADR-056): 23.2(a) on every EU label, 23.2(b) contents on the 12 shelf packs.
    ("eu-device-name.yaml", "EU-DEVICE-NAME@1.0", ":EU-", 24, {"DEVICE_IDENTIFICATION"}),
    ("eu-package-contents.yaml", "EU-PACKAGE-CONTENTS@1.0", "shelf:EU-", 12, {"PACKAGE_CONTENTS"}),
    # 10 Dec: the date-presence policy, split from the 801.18 format rule (RA review, Q5).
    ("us-expiry-presence-policy.yaml", "US-EXPIRY-PRESENCE-POLICY@1.0", ":US-", 8, {"USE_BY_DATE"}),
    # No SKU is custom-made: no label changes until that fact is set (test_eu_label_contents).
    ("eu-custom-made.yaml", "EU-CUSTOM-MADE@1.0", ":EU-", 0, {"CUSTOM_MADE_STATEMENT"}),
    # 10 Dec (RA review, Q12): storage 23.2(k), warning 23.2(m), investigational words 23.2(q).
    (
        "eu-storage-conditions.yaml",
        "EU-STORAGE-CONDITIONS@1.0",
        ":EU-",
        24,
        {"STORAGE_CONDITIONS_STATEMENT"},
    ),
    (
        "eu-immediate-warning.yaml",
        "EU-IMMEDIATE-WARNING@1.0",
        ":EU-",
        24,
        {"IMMEDIATE_WARNING_STATEMENT"},
    ),
    (
        "eu-investigational-wording.yaml",
        "EU-INVESTIGATIONAL-WORDING@1.0",
        ":EU-",
        0,
        {"INVESTIGATIONAL_ONLY_STATEMENT"},
    ),
]


def rule_add(rule_file: str) -> dict[str, Any]:
    raw = yaml.safe_load((DATA_DIR / "curated_rules/proposed" / rule_file).read_text("utf-8"))
    return {
        "type": "rule_add",
        "rule_file": rule_file,
        "content_hash": Rule.model_validate(raw).content_hash,
    }


def simulate(env: Env, rule_file: str) -> dict[str, Any]:
    env.as_user("engineer")
    r = env.c.post(
        "/api/v1/changes/simulate",
        json={"change": rule_add(rule_file), "effective_at": "2026-12-07T00:00:00Z"},
    )
    assert r.status_code == 201, r.text
    body: dict[str, Any] = r.json()
    return body


@pytest.mark.parametrize(("rule_file", "rule_key", "market", "n", "created"), CASES)
def test_each_gap_rule_loads_and_is_provisional_until_a_human_signs(
    rule_file: str, rule_key: str, market: str, n: int, created: set[str]
) -> None:
    """FR-12, ADR-015: fixtures pass, citation verified, review never recorded as human."""
    rule = load_proposed_rule(rule_file)
    assert rule.key == rule_key
    assert rule.review.reviewer_kind == "ai_provisional"
    assert rule.source.is_verified and rule.source.evidence_ref
    assert rule.key not in {r.key for r in load_dataset().rules}  # never active by itself


@pytest.mark.parametrize(("rule_file", "rule_key", "market", "n", "created"), CASES)
def test_rule_add_names_every_affected_variant_and_the_new_elements(
    env: Env, rule_file: str, rule_key: str, market: str, n: int, created: set[str]
) -> None:
    """FR-22/FR-30: the new elements exist on no current label, so only closure can name them."""
    active_before = RuleSet.active(load_dataset().rules).hash
    body = simulate(env, rule_file)
    affected = {v["variant_id"]: v for v in body["affected"]}
    assert len(affected) == n and all(market in v for v in affected)
    assert all(set(v["created"]) == created for v in affected.values())
    assert all(v["why"][0]["rules"] == [rule_key] for v in affected.values())
    assert set(body["where_used_baseline"]["new_elements_not_findable"]) == set(affected)
    assert RuleSet.active(load_dataset().rules).hash == active_before


def test_use_by_date_is_printed_iso_and_released_through_the_gate(env: Env) -> None:
    """23.2(i) end to end: draft -> redline -> verify -> RA + QA -> release -> trace."""
    cid = simulate(env, "eu-use-by-date.yaml")["change_id"]
    assert env.c.post(f"/api/v1/changes/{cid}/commit", headers=idem()).status_code == 200
    revs = env.c.post(f"/api/v1/changes/{cid}/draft-labels").json()["revisions"]
    assert len(revs) == 24
    rev = next(x["revision_id"] for x in revs if x["variant_id"] == EU_UNIT_DE)

    red = env.c.get(f"/api/v1/labels/{rev}/redline").json()
    assert red["added"] == ["USE_BY_DATE"] and red["removed"] == [] and red["changed"] == []

    v = env.c.post(f"/api/v1/labels/{rev}/verify").json()
    assert v["status"] == "PENDING_RA", v

    pdf = env.c.get(f"/api/v1/labels/{rev}/artwork", params={"format": "pdf"})
    assert pdf.status_code == 200, pdf.text
    words = [w[4] for w in pymupdf.open(stream=pdf.content, filetype="pdf")[0].get_text("words")]
    dates = [w for w in words if ISO_DATE.match(w)]
    assert len(dates) == 1, words  # one printed use-by date, YYYY-MM-DD (801.18(a) format)

    assert sign(env, "ra", rev, v["artifact_hash"]).json()["status"] == "PENDING_QA"
    assert sign(env, "qa", rev, v["artifact_hash"]).json()["status"] == "APPROVED"
    approve_siblings(env, cid, rev)  # ADR-037: the shelf box of the same change releases with it
    assert release(env, rev).status_code == 200
    t = env.c.get(f"/api/v1/labels/{rev}/trace/USE_BY_DATE").json()
    assert t["missing_links"] == [], t["missing_links"]
    assert t["rules"][0]["rule"] == "EU-USE-BY-DATE@1.0"


def test_us_and_eu_date_rules_agree_on_one_element(env: Env) -> None:
    """FR-21: the US date-format rule adds USE_BY_DATE to US labels only; values agree (one
    symbol), so a later EU rule never conflicts with it."""
    body = simulate(env, "us-date-format.yaml")
    assert US_UNIT in {v["variant_id"] for v in body["affected"]}
    assert not body.get("conflicts")


# ---- ADR-038: all EU rules in one change, and labels that are not complete say so ----

EU_FILES = [
    "eu-mfr-name-address.yaml",
    "eu-authorised-rep.yaml",
    "eu-use-by-date.yaml",
    "eu-md-indication.yaml",
    "eu-device-name.yaml",  # phase 3; EU-PACKAGE-CONTENTS (shelf packs only) is tested alone
]
EU_ELEMENTS = {
    "MANUFACTURER_NAME",
    "MANUFACTURER_ADDRESS",
    "AUTHORISED_REP_NAME",
    "AUTHORISED_REP_ADDRESS",
    "USE_BY_DATE",
    "MEDICAL_DEVICE_INDICATION",
    "DEVICE_IDENTIFICATION",
}


def rules_add(files: list[str]) -> dict[str, Any]:
    refs = [{k: v for k, v in rule_add(f).items() if k != "type"} for f in files]
    return {"type": "rules_add", "rules": refs}


def gaps(report: dict[str, Any]) -> set[str]:
    found = [f for f in report["findings"] if f["check_id"] == "REQUIREMENT_NOT_IN_FORCE"]
    assert all(f["severity"] == "review" for f in found)
    return {e for f in found for e in f["expected"]}


def test_eu_label_is_completed_by_one_change(env: Env) -> None:
    """Simulate -> commit -> draft -> verify -> RA + QA -> release, once for the five rules."""
    env.as_user("engineer")
    r = env.c.post(
        "/api/v1/changes/simulate",
        json={"change": rules_add(EU_FILES), "effective_at": "2026-12-07T00:00:00Z"},
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert len(body["affected"]) == 24 and all(":EU-" in v["variant_id"] for v in body["affected"])
    assert all(set(v["created"]) == EU_ELEMENTS for v in body["affected"])
    cid = body["change_id"]
    assert env.c.post(f"/api/v1/changes/{cid}/commit", headers=idem()).status_code == 200
    revs = env.c.post(f"/api/v1/changes/{cid}/draft-labels").json()["revisions"]
    assert len(revs) == 24 and all(x["blocked_reason"] is None for x in revs)
    rev = next(x["revision_id"] for x in revs if x["variant_id"] == EU_UNIT_DE)
    v = env.c.post(f"/api/v1/labels/{rev}/verify").json()
    # Two newer known requirements stay open (10 Dec, RA review): storage and warning. Their phrases
    # unreviewed drafts, so they are not part of this release test; the label says they are missing.
    assert gaps(v) == {"STORAGE_CONDITIONS_STATEMENT", "IMMEDIATE_WARNING_STATEMENT"}
    assert v["verdict"] == "REVIEW_REQUIRED", v["findings"]

    pdf = env.c.get(f"/api/v1/labels/{rev}/artwork", params={"format": "pdf"}).content
    text = " ".join(pymupdf.open(stream=pdf, filetype="pdf")[0].get_text().split())
    for expected in ("Zenith Demo Medical Pvt. Ltd.", "Zenith Demo EU Representative B.V."):
        assert expected in text

    assert sign(env, "ra", rev, v["artifact_hash"]).json()["status"] == "PENDING_QA"
    assert sign(env, "qa", rev, v["artifact_hash"]).json()["status"] == "APPROVED"
    approve_siblings(env, cid, rev)
    assert release(env, rev).status_code == 200


def test_the_combined_change_applies_all_rules_or_none(env: Env) -> None:
    env.as_user("engineer")
    stale = rules_add(EU_FILES)
    stale["rules"][3]["content_hash"] = "sha256:" + "0" * 64
    twice = rules_add([EU_FILES[0], EU_FILES[0]])
    for change, code in ((stale, "CHANGE_INVALID"), (twice, None), (rules_add(EU_FILES[:1]), None)):
        r = env.c.post("/api/v1/changes/simulate", json={"change": change})
        assert r.status_code == 422, r.text
        if code:
            assert r.json()["error"]["code"] == code


@pytest.mark.parametrize(
    ("variant", "missing", "verdict"),
    [
        (
            EU_UNIT_DE,
            EU_ELEMENTS | {"STORAGE_CONDITIONS_STATEMENT", "IMMEDIATE_WARNING_STATEMENT"},
            "REVIEW_REQUIRED",
        ),
        # US-DATE-FORMAT is policy, not a gap; 801.109(b)(2) (proposed 10 Dec) is a legal gap
        (US_UNIT, {"METHOD_OF_USE_STATEMENT"}, "REVIEW_REQUIRED"),
    ],
)
def test_a_label_missing_known_requirements_does_not_look_complete(
    env: Env, variant: str, missing: set[str], verdict: str
) -> None:
    env.as_user("engineer")
    rev = env.c.post("/api/v1/labels/draft", json={"variant_id": variant}).json()["revision_id"]
    v = env.c.post(f"/api/v1/labels/{rev}/verify").json()
    assert gaps(v) == missing
    assert v["verdict"] == verdict and v["status"] == "PENDING_RA"
    pdf = env.c.get(f"/api/v1/labels/{rev}/artwork", params={"format": "pdf"}).content
    checked = env.c.post(
        "/api/v1/compliance/check-upload",
        json={"variant_id": variant, "file_b64": base64.b64encode(pdf).decode()},
    ).json()
    assert gaps(checked) == missing and checked["verdict"] == verdict
