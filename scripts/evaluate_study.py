"""Evaluate a frozen Stage 2 confirmation study, Stage 4 model and independent recall ratings."""

import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import NormalDist, median

if __package__:
    from . import study_statistics as stats
    from .confusion_model import predictions, read
else:
    import study_statistics as stats
    from confusion_model import predictions, read

from labeltwin.domain.hashing import content_hash
from labeltwin.domain.perception import Observation
from labeltwin.domain.perception_risk import PairForecast


def read_trials(study, catch_trials=()):
    protocol = {k: v for k, v in study.items() if k not in {"sessions", "observations"}}
    run = content_hash(protocol)
    observations = {}
    origin = "simulation" if study["simulated"] else "human"
    for raw in study["observations"]:
        o = Observation.model_validate_json(json.dumps(raw))
        key = o.participant_id, o.trial_id
        if key in observations or o.origin != origin or o.run_id != run:
            raise ValueError("duplicate trial or invalid provenance")
        observations[key] = o
    catches = {(r["participant_id"], str(r["trial_id"])) for r in catch_trials}
    if len(catches) != len(catch_trials):
        raise ValueError("duplicate catch allocation")
    if study.get("schedule_version") == 2:
        from scripts.multifamily_study import schedule

        frozen = set()
        for session in study["sessions"]:
            if session["allocation"] != schedule(protocol, session["phase"], session["slot"]):
                raise ValueError("allocation differs from frozen schedule")
            if session["phase"] == "confirmation":
                frozen.update(
                    (session["participant_id"], str(i))
                    for i, t in enumerate(session["allocation"], 1)
                    if t["trial_role"] == "catch"
                )
        if catches and catches != frozen:
            raise ValueError("external catches differ from frozen schedule")
        catches = frozen
    unmatched = catches.copy()
    failed_catches = []
    people = set()
    rows = []
    counts = Counter()
    trace = []
    enrolled = complete = 0
    for session in study["sessions"]:
        person = session["participant_id"]
        if person in people:
            raise ValueError("duplicate participant allocation")
        people.add(person)
        planned = []
        session_obs = {}
        catch_results = []
        for idx, t in enumerate(session["allocation"], 1):
            o = observations.pop((person, str(idx)), None)
            if t["run_id"] != run or t["phase"] not in ("practice", session["phase"]):
                raise ValueError("allocation differs from run or phase")
            if o:
                session_obs[str(idx)] = o
                raw = o.model_dump(mode="json")
                if any(raw[k] != v for k, v in t.items()):
                    raise ValueError("observation differs from allocation")
            if session["phase"] == "confirmation" and t["phase"] != "practice":
                counts[o.outcome if o else "not_started"] += 1
                if (person, str(idx)) in catches:
                    unmatched.remove((person, str(idx)))
                    if o and o.outcome == "answered":
                        if o.task == "pick":
                            correct = o.presented[o.selected_index].sku == o.target_sku
                            chance = 1 / len(o.presented)
                        else:
                            correct = (o.target_sku == o.presented[0].sku) == o.match_response
                            chance = 0.5
                        catch_results.append((int(correct), chance))
                    else:
                        catch_results.append((0, 1.0))
                planned.append(o)
        if study.get("schedule_version") == 2:
            interrupted = any(o is None or o.outcome == "incomplete" for o in planned)
            below_chance = sum(y for y, _ in catch_results) < sum(p for _, p in catch_results)
            for idx, t in enumerate(session["allocation"], 1):
                role = t["trial_role"]
                reason = role
                if role == "scored":
                    if session["phase"] != "confirmation":
                        reason = session["phase"]
                    elif interrupted:
                        reason = "incomplete_session"
                    elif below_chance:
                        reason = "below_chance_session"
                    else:
                        o = session_obs[str(idx)]
                        reason = "included" if o.outcome == "answered" else o.outcome
                trace.append(
                    dict(
                        participant_id=person,
                        trial_id=str(idx),
                        reason=reason,
                        included=reason == "included",
                        **t,
                    )
                )
        if session["phase"] != "confirmation":
            continue
        enrolled += 1
        # Timeouts are observed outcomes; incomplete or absent trials flag interrupted sessions.
        if not planned or any(o is None or o.outcome == "incomplete" for o in planned):
            continue
        complete += 1
        if catch_results and sum(y for y, _ in catch_results) < sum(p for _, p in catch_results):
            failed_catches.append(person)
            continue
        for o in planned:
            if (person, o.trial_id) in catches or o.trial_role == "filler":
                continue
            if o.outcome != "answered":
                continue
            pick = o.task == "pick"
            actual = (
                o.presented[o.selected_index].sku == o.target_sku
                if pick
                else o.presented[0].sku == o.target_sku
            )
            rows.append(
                dict(
                    person=person,
                    trial=o.trial_id,
                    item=o.family_hash + "/" + o.target_sku,
                    light=o.lighting,
                    arm=o.condition,
                    task=o.task,
                    error=int(not actual if pick else actual != o.match_response),
                    signal=actual,
                    yes=o.match_response,
                    ms=o.elapsed_ms,
                    obs=o,
                )
            )
    if unmatched:
        raise ValueError("catch references unknown scored confirmation allocation")
    if observations:
        raise ValueError("observation without allocation")
    return (
        run,
        origin,
        rows,
        dict(
            **({"trial_trace": trace} if trace else {}),
            enrolled=enrolled,
            complete=complete,
            excluded_incomplete=enrolled - complete,
            excluded_below_chance=len(failed_catches),
            included_sessions=complete - len(failed_catches),
            prespecified_catches=len(catches),
            allocated_trials=sum(counts.values()),
            trial_outcomes=dict(counts),
        ),
    )


def dprime(rows):
    positives = [r["yes"] for r in rows if r["signal"]]
    negatives = [r["yes"] for r in rows if not r["signal"]]
    if not positives or not negatives:
        return None
    normal = NormalDist()
    return normal.inv_cdf((sum(positives) + 0.5) / (len(positives) + 1)) - normal.inv_cdf(
        (sum(negatives) + 0.5) / (len(negatives) + 1)
    )


def outcomes(rows):
    picks = [r for r in rows if r["task"] == "pick"]
    checks = [r for r in rows if r["task"] == "verify"]
    arms = {}
    for arm in stats.ARMS:
        arr = [r for r in picks if r["arm"] == arm]
        times = [r["ms"] for r in arr if not r["error"]]
        v = [r for r in checks if r["arm"] == arm]
        arms[arm] = dict(
            answered_picks=len(arr),
            wrong=sum(r["error"] for r in arr),
            wrong_rate=sum(r["error"] for r in arr) / len(arr) if arr else None,
            median_correct_ms=median(times) if times else None,
            answered_verify=len(v),
            verify_dprime=dprime(v),
        )
    people = sorted({r["person"] for r in rows})
    secondary = {}
    for outcome in ("correct_pick_ms", "verify_dprime"):
        diffs = []
        for person in people:
            values = []
            for arm in ("designer", "variantsafe"):
                arr = [r for r in rows if r["person"] == person and r["arm"] == arm]
                times = [r["ms"] for r in arr if r["task"] == "pick" and not r["error"]]
                values.append(
                    dprime([r for r in arr if r["task"] == "verify"])
                    if outcome == "verify_dprime"
                    else median(times)
                    if times
                    else None
                )
            if None not in values:
                diffs.append(values[1] - values[0])
        secondary[outcome] = dict(
            paired_participants=len(diffs),
            median_difference=median(diffs) if diffs else None,
            p=stats.paired_sign(diffs),
        )
    adjusted = stats.holm({k: v["p"] for k, v in secondary.items()})
    for k, v in secondary.items():
        v["holm_p"] = adjusted[k]
    return dict(
        by_arm=arms,
        by_lighting={
            light: {
                a: dict(answered=len(sub), wrong=sum(r["error"] for r in sub))
                for a in stats.ARMS
                for sub in [[r for r in picks if r["light"] == light and r["arm"] == a]]
            }
            for light in sorted({r["light"] for r in picks})
        },
        comparisons={a: stats.comparison(picks, a) for a in ("designer", "original")},
        mixed_effects=stats.mixed(picks),
        secondary=secondary,
    )


def decision_metrics(events, trials, model_hash):
    """Evaluate recorded Stage 5 verdicts on exactly the observed directional opportunities."""
    latest = {}
    for event in sorted(events, key=lambda e: e["seq"]):
        payload = event["payload"]
        f = PairForecast.model_validate_json(json.dumps(payload["forecast"]))
        r = payload["result"]
        if f.digest() != r["forecast_hash"] or r["verdict"] not in ("ACCEPT", "REVIEW", "ABSTAIN"):
            raise ValueError("invalid Stage 5 decision export")
        if f.model_hash != model_hash:
            continue
        key = (
            f.family_hash,
            f.participant,
            f.trial,
            f.condition,
            f.lighting,
            f.origin,
            tuple(a.pdf_hash for a in f.shelf),
            f.pair[0].sku,
            f.pair[1].sku,
        )
        latest[key, r["policy_hash"]] = r["verdict"]
    grouped = defaultdict(list)
    for (key, _), verdict in latest.items():
        grouped[key].append(verdict)
    counts = Counter()
    errors = 0
    for trial in trials:
        o = trial["obs"]
        for j, art in enumerate(o.presented):
            if art.sku == o.target_sku:
                continue
            key = (
                o.family_hash,
                o.participant_id,
                o.trial_id,
                o.condition,
                o.lighting,
                o.origin,
                tuple(a.pdf_hash for a in o.presented),
                o.target_sku,
                art.sku,
            )
            verdicts = grouped.get(key, [])
            # Multiple applicable policies must all accept for a pair to count as auto-accepted.
            verdict = next(
                (v for v in ("ABSTAIN", "REVIEW", "ACCEPT") if v in verdicts), "UNRECORDED"
            )
            counts[verdict] += 1
            errors += int(verdict == "ACCEPT" and j == o.selected_index)
    n = sum(counts.values())
    judged = n - counts["UNRECORDED"]
    return dict(
        opportunities=n,
        recorded=judged,
        verdicts=dict(counts),
        abstention_rate=counts["ABSTAIN"] / judged if judged else None,
        accepted_coverage=counts["ACCEPT"] / n if n else None,
        errors_among_accepted=errors,
        accepted_error_rate=errors / counts["ACCEPT"] if counts["ACCEPT"] else None,
    )


def heldout(rows, study, features, model, external, decisions):
    held = {f["digest"] for f in study["families"] if f["held_out"]}
    trials = [r for r in rows if r["task"] == "pick" and r["obs"].family_hash in held]
    pred = predictions(model, study, features)
    forecasts = {(p["participant"], p["trial"]): p for p in pred["predictions"]}
    ids = {
        (
            f["record"]["family_hash"],
            f["record"]["artwork"]["variant_id"],
            f["record"]["artwork"]["pdf_hash"],
        ): f["feature_hash"]
        for f in features["records"]
    }
    pixels = {
        tuple(sorted((p["left_hash"], p["right_hash"]))): p["image_rgb_rms"]
        for p in features["pairs"]
    }
    given = {}
    for r in external:
        key = r["target_hash"], r["alternative_hash"]
        if key in given:
            raise ValueError("duplicate external baseline pair")
        for k in ("dreamsim_similarity", "adjacency_score"):
            if k in r and not math.isfinite(r[k]):
                raise ValueError("nonfinite external baseline")
        if "flagged" in r and (type(r["flagged"]) is not bool or not r.get("match_id")):
            raise ValueError("flag requires a boolean and matched set ID")
        given[key] = r
    pairs = []
    cal = []
    for row in trials:
        o = row["obs"]
        p = forecasts.get((o.participant_id, o.trial_id))
        if p is None:
            continue
        target = p["skus"].index(o.target_sku)
        cal.append((1 - p["mean"][target], row["error"]))
        hashes = [a.pdf_hash for a in o.presented]
        keys = [ids[(o.family_hash, a.variant_id, a.pdf_hash)] for a in o.presented]
        for j in range(len(o.presented)):
            if j == target:
                continue
            key = hashes[target], hashes[j]
            pairs.append(
                dict(
                    pair=key,
                    model=p["mean"][j],
                    wrong_choice=int(j == o.selected_index),
                    image_similarity=-pixels[tuple(sorted((keys[target], keys[j])))],
                    **{
                        k: v
                        for k, v in given.get(key, {}).items()
                        if k in ("dreamsim_similarity", "adjacency_score", "match_id", "flagged")
                    },
                )
            )
    ranks = {k: stats.rank_pairs(pairs, k) for k in ("model", "image_similarity")}
    for k in ("dreamsim_similarity", "adjacency_score"):
        available = [r for r in pairs if k in r]
        ranks[k] = dict(
            baseline=stats.rank_pairs(available, k),
            model_same_rows=stats.rank_pairs(available, "model"),
            missing=len(pairs) - len(available),
        )
    matches = defaultdict(lambda: defaultdict(list))
    for r in pairs:
        if "flagged" in r:
            matches[r["match_id"]][r["flagged"]].append(r["wrong_choice"])
    differences = [
        sum(v[True]) / len(v[True]) - sum(v[False]) / len(v[False])
        for v in matches.values()
        if v[True] and v[False]
    ]
    return dict(
        model_status=pred["status"],
        model_hash=pred.get("model_hash"),
        calibration=stats.calibration(cal, len(trials)),
        rankings=ranks,
        recorded_decisions=decision_metrics(decisions, trials, pred.get("model_hash")),
        flag_validity=dict(
            complete_matched_sets=len(differences),
            total_sets=len(matches),
            mean_flagged_minus_control=sum(differences) / len(differences) if differences else None,
        ),
    )


def evaluate(study, features, model, plan, baselines, decisions=(), catch_trials=()):
    run, origin, rows, counts = read_trials(study, catch_trials)
    if features["run_id"] != run:
        raise ValueError("features from different run")
    required = plan["participants_per_arm"]
    group_counts = {
        a: len({r["person"] for r in rows if r["arm"] == a and r["task"] == "pick"})
        for a in stats.ARMS
    }
    paired = outcomes(rows)
    target_met = all(group_counts[a] >= required for a in ("designer", "variantsafe")) and all(
        paired["by_arm"][a]["answered_picks"] >= plan["cluster_trials_per_arm"]
        for a in ("designer", "variantsafe")
    )
    return dict(
        run_id=run,
        origin=origin,
        eligibility=counts,
        power_plan=plan,
        participants_by_arm=group_counts,
        information_status="NO_ANSWERED_PICKS"
        if not any(group_counts.values())
        else "BELOW_PLANNED_SAMPLE"
        if not target_met
        else "PLANNED_SAMPLE_REACHED",
        outcomes=paired,
        held_out=heldout(rows, study, features, model, baselines, decisions),
        catch_allocation_hash=content_hash(
            [
                (r["participant_id"], r["trial_id"])
                for r in counts.get("trial_trace", [])
                if r["phase"] == "confirmation" and r["trial_role"] == "catch"
            ]
            if study.get("schedule_version") == 2
            else catch_trials
        ),
        study_export_hash=content_hash(study),
        decision_export_hash=content_hash(decisions),
        baseline_input_hash=content_hash(baselines),
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="cmd", required=True)
    for name in ("power", "evaluate"):
        cmd = sub.add_parser(name)
        cmd.add_argument("--baseline-rate", type=float, required=True)
        cmd.add_argument("--alternative-rate", type=float, required=True)
        cmd.add_argument("--trials-per-arm", type=int, required=True, help="per participant")
        cmd.add_argument("--icc", type=float, required=True)
        if name == "evaluate":
            for k in ("study", "features", "model"):
                cmd.add_argument(k, type=Path)
            cmd.add_argument("--baselines", type=Path)
            cmd.add_argument("--baseline-pin")
            cmd.add_argument("--decisions", type=Path)
            cmd.add_argument("--catch-trials", type=Path)
    sub.add_parser("trace").add_argument("study", type=Path)
    cmd = sub.add_parser("agreement")
    cmd.add_argument("ratings", type=Path)
    args = cli.parse_args()
    if args.cmd == "trace":
        result = read_trials(read(args.study))[3]
    elif args.cmd == "agreement":
        with args.ratings.open(encoding="utf-8-sig", newline="") as stream:
            result = stats.agreement(csv.DictReader(stream))
    else:
        result = stats.power(
            args.baseline_rate, args.alternative_rate, args.trials_per_arm, args.icc
        )
        if args.cmd == "evaluate":
            study = read(args.study)
            baselines = read(args.baselines) if args.baselines else []
            if (
                study.get("schedule_version") == 2
                and not study["simulated"]
                and not args.baseline_pin
            ):
                raise ValueError(
                    "a frozen baseline pin is required for human confirmation analysis"
                )
            if isinstance(baselines, dict) or args.baseline_pin:
                from scripts.evaluation_freeze import verified

                frozen = verified(args.baselines, args.baseline_pin, "baseline")
                protocol = {k: v for k, v in study.items() if k not in ("sessions", "observations")}
                if frozen["run_id"] != content_hash(protocol):
                    raise ValueError("baseline belongs to a different protocol")
                baselines = frozen["rows"]
            result = evaluate(
                study,
                read(args.features),
                read(args.model),
                result,
                baselines,
                read(args.decisions) if args.decisions else [],
                read(args.catch_trials) if args.catch_trials else [],
            )
    print(json.dumps(result, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
