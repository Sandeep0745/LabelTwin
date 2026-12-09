import io
import json
import zipfile

import pymupdf
import pytest

from labeltwin.domain.hashing import bytes_hash
from labeltwin.evidence.pack import verify_pack
from tests.integration.test_governance_api import release, sign
from tests.integration.test_sibling_impact import DEFAULT, PATH


@pytest.mark.parametrize(("option", "reopened"), [("original", 0), ("new_only", 0), ("both", 1)])
def test_review_to_signed_pack(env, option, reopened):
    env.as_user("engineer")
    proposal = env.c.post(PATH, json={**DEFAULT, "french_size": 10}).json()
    sibling = proposal["siblings"][0]["proof"]["sku"]
    url = f"{PATH}/{proposal['proposal_id']}/designs"
    result = env.c.get(url, params={"sibling": sibling})
    assert result.status_code == 200, result.text
    report = result.json()
    assert report["options"][option]["reopened"] == reopened
    assert (
        report["proofs"]["new_large"]["header_pt"] > report["proofs"]["new_original"]["header_pt"]
    )
    assert report["proofs"]["new_original"]["pdf_hash"] == proposal["candidate"]["pdf_hash"]
    choice = dict(
        option=option,
        sibling=sibling,
        reason="Reviewed both printed gauge fields",
        comparison_hash=report["comparison_hash"],
        risk_family_hash=report.get("risk_family_hash"),
    )
    assert (
        env.c.post(
            url + "/select", json={**choice, "comparison_hash": "sha256:" + "0" * 64}
        ).status_code
        == 409
    )
    assert env.c.post(url + "/select", json={**choice, "reason": " "}).status_code == 422
    response = env.c.post(url + "/select", json=choice)
    assert response.status_code == 200, response.text
    decision = response.json()
    assert env.c.post(url + "/select", json=choice).json() == decision
    assert len(decision["revisions"]) == 1 + reopened
    for revision in decision["revisions"]:
        rid = revision["revision_id"]
        env.as_user("engineer")
        verified = env.c.post(f"/api/v1/labels/{rid}/verify").json()
        assert verified["status"] == "PENDING_RA", verified
        assert release(env, rid).status_code == 409
        h = decision["accepted_hashes"][revision["variant_id"]]
        assert verified["artifact_hash"] == h
        assert sign(env, "ra", rid, h).json()["status"] == "PENDING_QA"
        assert sign(env, "qa", rid, h).json()["status"] == "APPROVED"
        assert release(env, rid).json()["status"] == "RELEASED"
        pack = env.c.get(f"/api/v1/evidence/{rid}/download").content
        assert verify_pack(pack) == []
        with zipfile.ZipFile(io.BytesIO(pack)) as archive:
            assert bytes_hash(archive.read("artwork/label.pdf")) == h
            assert json.loads(archive.read("design/decision.json"))["reason"] == choice["reason"]
            assert set(json.loads(archive.read("design/decision.json"))["rejected_options"]) == set(
                report["options"]
            ) - {option}
            for key, proof in report["proofs"].items():
                pdf = archive.read(f"design/proofs/{key}.pdf")
                assert bytes_hash(pdf) == proof["pdf_hash"]
                with pymupdf.open(stream=pdf, filetype="pdf") as doc:
                    span = doc[0].get_text("dict")["blocks"][0]["lines"][0]["spans"][0]
                    assert span["size"] == pytest.approx(proof["header_pt"])
    assert (
        env.c.get(f"/api/v1/changes/{decision['change_id']}/impact").json()["status"] == "RELEASED"
    )
    env.as_user("engineer")
    sim = env.c.post(
        "/api/v1/changes/simulate",
        json={"change": {"type": "facts", "skus": "all", "set": {"shelf_life_months": 30}}},
    )
    assert sim.status_code == 201, sim.text
    assert sim.json()["variant_count"] == 33
    next_proposal = env.c.post(PATH, json={**DEFAULT, "french_size": 8})
    assert next_proposal.status_code == 201, next_proposal.text
    assert proposal["candidate"]["sku"] in {
        s["proof"]["sku"] for s in next_proposal.json()["siblings"]
    }


def test_unrenderable_alternative_keeps_original_available(env, monkeypatch):
    from dataclasses import replace

    from labeltwin_api.services import labels

    env.as_user("engineer")
    proposal = env.c.post(PATH, json={**DEFAULT, "french_size": 10}).json()
    sibling = proposal["siblings"][0]["proof"]["sku"]
    url = f"{PATH}/{proposal['proposal_id']}/designs"
    author = labels.author

    def limited_space(ds, family, rules, ctx, on, layout=None):
        result = author(ds, family, rules, ctx, on, layout)
        if family.sku(ctx.sku).prominent_headers:
            return replace(result, rendered=None, blocked_reason="Insufficient space")
        return result

    monkeypatch.setattr(labels, "author", limited_space)
    report = env.c.get(url, params={"sibling": sibling}).json()
    assert report["proofs"]["new_large"]["verdict"] == "LAYOUT_BLOCKED"
    assert "new_large" not in report["images"]
    body = dict(
        reason="Only the original fits", sibling=sibling, comparison_hash=report["comparison_hash"]
    )
    rejected = env.c.post(url + "/select", json={**body, "option": "new_only"})
    assert rejected.status_code == 409
    assert rejected.json()["error"]["code"] == "DESIGN_BLOCKED"
    assert env.c.post(url + "/select", json={**body, "option": "original"}).status_code == 200


def test_family_search_rejects_third_sibling_conflict_and_releases_minimum(env, tmp_path):
    sibling = "CVC-7020-20-1L"

    def propose(gauge):
        env.as_user("engineer")
        proposal = env.c.post(PATH, json={**DEFAULT, "french_size": gauge}).json()
        url = f"{PATH}/{proposal['proposal_id']}/designs"
        response = env.c.get(url, params={"sibling": sibling})
        assert response.status_code == 200, response.text
        return url, response.json()

    def choose(url, report, option):
        return env.c.post(
            url + "/select",
            json=dict(
                sibling=sibling,
                option=option,
                reason="Inspect every rendered sibling",
                comparison_hash=report["comparison_hash"],
                risk_family_hash=report.get("risk_family_hash"),
            ),
        )

    def release_all(decision):
        for rev in decision["revisions"]:
            env.as_user("engineer")
            rid = rev["revision_id"]
            digest = decision["accepted_hashes"][rev["variant_id"]]
            assert env.c.post(f"/api/v1/labels/{rid}/verify").json()["artifact_hash"] == digest
            sign(env, "ra", rid, digest)
            sign(env, "qa", rid, digest)
            assert release(env, rid).json()["status"] == "RELEASED"

    # Place a released 13 pt third sibling on the shelf.
    url, default = propose(9)
    rec = default["family_search"]
    assert rec["pairs_checked"] == 10 and rec["family_layouts"] == 243
    assert rec["reopened"] == [] and rec["layout"][default["sku"]["id"]] == "new_large"
    assert choose(url, default, "original").json()["error"]["code"] == "FAMILY_CONFLICT"

    url, ten = propose(10)
    assert ten["family_search"]["reopened"] == []
    release_all(choose(url, ten, "new_only").json())

    url, eight = propose(8)
    search = eight["family_search"]
    assert search["pairs_checked"] == 15 and search["family_layouts"] == 729
    assert search["status"] == "RECOMMEND" and search["reopened"] == [sibling]
    assert search["layout"][eight["sku"]["id"]] == "new_original"
    conflicts = eight["options"]["new_only"]["family_conflicts"]
    assert len(conflicts) == 1 and set(conflicts[0]) == {eight["sku"]["id"], ten["sku"]["id"]}
    assert choose(url, eight, "new_only").json()["error"]["code"] == "FAMILY_CONFLICT"
    # Verify a Stage 5 governed selection on exactly this six-pouch shelf.
    from tests.integration.test_confusion_model import fitted_fixture

    model, *_ = fitted_fixture(tmp_path)
    model = json.loads(json.dumps(model))

    def predict(layout):
        response = env.c.post(
            url + "/forecast", params={"sibling": sibling}, json=dict(model=model, layout=layout)
        )
        assert response.status_code == 200, response.text
        return response.json()

    evaluated = predict(search["layout"])
    alternative = dict(search["layout"])
    alternative[eight["sku"]["id"]] = "new_large"
    other = predict(alternative)
    scope = evaluated["risk_family_hash"]
    assert scope == other["risk_family_hash"] and other["forecasts"] != evaluated["forecasts"]
    assert sum(f["change"]["before_mean"] is not None for f in evaluated["forecasts"]) == 20
    assert len(evaluated["forecasts"]) == 30
    risk = "/api/v1/perception-risk"
    controls = []
    for forecast in evaluated["forecasts"]:
        target, alt = forecast["pair"]
        policy = dict(
            schema_version="1",
            family_hash=scope,
            policy_version="fixture-v1",
            target_sku=target["sku"],
            alternative_sku=alt["sku"],
            severity=2,
            co_exposure=0.5,
            tau=1.0,
            delta=1.0,
            max_support_distance=1e9,
            basis="simulation",
        )
        controls.append(dict(policy=policy, forecast=forecast))
    action = dict(action="approve", reason="stage 6 synthetic integration")
    env.as_user("ra")
    for c in controls:
        assert (
            env.c.post(risk + "/policies", json=dict(policy=c["policy"], **action)).status_code
            == 200
        )
    env.as_user("qa")
    for c in controls:
        assert (
            env.c.post(risk + "/model-use", json=dict(forecast=c["forecast"], **action)).status_code
            == 200
        )
        assert env.c.post(risk + "/decisions", json=c).json()["verdict"] == "ACCEPT"
    env.as_user("engineer")
    eight = env.c.get(url, params=dict(sibling=sibling, risk_family_hash=scope)).json()
    search = eight["family_search"]
    assert search["status"] == "RECOMMEND"
    successful = search["groups"][0]["alternatives"][-1]["risk"]
    assert len(successful["candidate_forecasts"]) == 30
    assert {r["forecast_hash"] for r in successful["approval_records"]} == {
        f["forecast_hash"] for f in successful["candidate_forecasts"]
    }
    response = choose(url, eight, "family")
    assert response.status_code == 200, response.text
    decision = response.json()
    assert decision["reopened"] == 1 and len(decision["revisions"]) == 2
    env.as_user("qa")
    last = controls[-1]
    assert (
        env.c.post(
            risk + "/model-use",
            json=dict(forecast=last["forecast"], action="revoke", reason="fixture withdrawal"),
        ).status_code
        == 200
    )
    denied = release(env, decision["revisions"][0]["revision_id"])
    assert denied.json()["error"]["code"] == "RISK_APPROVAL_STALE"
    assert (
        env.c.post(risk + "/model-use", json=dict(forecast=last["forecast"], **action)).status_code
        == 200
    )
    assert env.c.post(risk + "/decisions", json=last).json()["verdict"] == "ACCEPT"
    release_all(decision)
    rid = decision["revisions"][0]["revision_id"]
    pack = env.c.get(f"/api/v1/evidence/{rid}/download").content
    assert verify_pack(pack) == []
    with zipfile.ZipFile(io.BytesIO(pack)) as archive:
        assert json.loads(archive.read("design/comparison.json"))["family_search"] == search
        events = json.loads(archive.read("audit/ledger_excerpt.json"))
        released = next(
            e["payload"]
            for e in events
            if e["event_type"] == "RELEASED" and e["entity_ref"] == "revision:" + rid
        )
        assert json.loads(archive.read("design/change-model.json"))["payload"]["model"] == model
        records = json.loads(archive.read("design/release-risk.json"))["records"]
        assert len(records) == 90
        trace = released["shelf_risk"]
        assert len(trace["approval_records"]) == 30
        assert released["artifact_hash"] in trace["selected_artwork"].values()
        assert all(r["model_hash"] == model["model_hash"] for r in trace["approval_records"])

    from tests.integration.test_selection_study import check_released_study

    check_released_study(pack, tmp_path)
    # No verified assignment of the three rendered styles resolves this shelf.
    url, nine = propose(9)
    assert nine["family_search"]["status"] == "ESCALATE"
    assert nine["family_search"]["layout"] == {}
    assert choose(url, nine, "family").json()["error"]["code"] == "FAMILY_ESCALATION"
