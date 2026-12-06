"""Statistical procedures for the frozen VariantSafe evaluation."""

import math
from collections import Counter, defaultdict
from statistics import NormalDist

import numpy as np
import pandas as pd
from scipy.stats import binomtest, rankdata, spearmanr
from statsmodels.genmod.bayes_mixed_glm import BinomialBayesMixedGLM

from labeltwin.evaluation.stats import wilson

NORMAL = NormalDist()
ARMS = ("designer", "variantsafe", "original")


def power(base, alternative, trials, icc, alpha=0.05, target=0.8):
    if not (
        0 < base < 1
        and 0 < alternative < 1
        and base != alternative
        and trials >= 1
        and 0 <= icc <= 1
        and 0 < alpha < 1
        and 0.5 < target < 1
    ):
        raise ValueError("invalid planning assumptions or zero effect")
    pooled = (base + alternative) / 2
    independent = (
        (
            NORMAL.inv_cdf(1 - alpha / 2) * math.sqrt(2 * pooled * (1 - pooled))
            + NORMAL.inv_cdf(target)
            * math.sqrt(base * (1 - base) + alternative * (1 - alternative))
        )
        / (base - alternative)
    ) ** 2
    inflated = independent * (1 + (trials - 1) * icc)
    return dict(
        independent_trials_per_arm=math.ceil(independent),
        cluster_trials_per_arm=math.ceil(inflated),
        participants_per_arm=math.ceil(inflated / trials),
        trials_per_person_per_arm=trials,
        baseline_rate=base,
        alternative_rate=alternative,
        icc=icc,
        alpha=alpha,
        target_power=target,
    )


def holm(values):
    result = {k: None for k in values}
    prev = 0.0
    for i, (key, p) in enumerate(
        sorted(((k, p) for k, p in values.items() if p is not None), key=lambda item: item[1])
    ):
        prev = max(prev, min(1.0, (len(values) - i) * p))
        result[key] = prev
    return result


def paired_sign(differences):
    nonzero = [d for d in differences if d != 0]
    return (
        float(binomtest(sum(d > 0 for d in nonzero), len(nonzero)).pvalue)
        if nonzero
        else (1.0 if differences else None)
    )


def comparison(rows, baseline):
    people = defaultdict(lambda: defaultdict(list))
    for r in rows:
        people[r["person"]][r["arm"]].append(r["error"])
    diffs = [
        np.mean(arms["variantsafe"]) - np.mean(arms[baseline])
        for arms in people.values()
        if arms["variantsafe"] and arms[baseline]
    ]
    interval = None
    if len(diffs) >= 2:
        rng = np.random.default_rng(42007)
        sample = [np.mean(rng.choice(diffs, size=len(diffs))) for _ in range(2000)]
        interval = np.quantile(sample, [0.025, 0.975]).tolist()
    return dict(
        paired_participants=len(diffs),
        mean_risk_difference=float(np.mean(diffs)) if diffs else None,
        participant_bootstrap_95=interval,
    )


def mixed(rows):
    df = pd.DataFrame(rows)
    if (
        not rows
        or df.person.nunique() < 3
        or df["item"].nunique() < 2
        or df.error.nunique() < 2
        or set(df.arm) != set(ARMS)
    ):
        return dict(
            status="UNAVAILABLE",
            reason="requires both outcomes, all arms, three participants and two items",
        )
    for arm in ("variantsafe", "original"):
        df[arm] = (df.arm == arm).astype(int)
    model = BinomialBayesMixedGLM.from_formula(
        "error ~ variantsafe + original + C(light)",
        {
            "person": "0+C(person)",
            "person_vs": "0+C(person):variantsafe",
            "person_original": "0+C(person):original",
            "item": "0+C(item)",
        },
        df,
        vcp_p=0.5,
        fe_p=2,
    )
    if np.linalg.matrix_rank(model.exog) < model.exog.shape[1]:
        return dict(
            status="UNAVAILABLE", reason="condition and lighting effects cannot be distinguished"
        )
    n = model.k_fep + model.k_vcp + model.k_vc
    fitted = model.fit_vb(mean=np.zeros(n), sd=np.full(n, 0.5), minim_opts={"maxiter": 1000})
    if not fitted.optim_retvals.success:
        return dict(status="UNAVAILABLE", reason="mixed model failed to converge")
    ix = model.exog_names.index("variantsafe")
    mean, sd = fitted.fe_mean[ix], fitted.fe_sd[ix]
    return dict(
        status="FITTED",
        method="variational Bayesian logistic mixed model; independent random effects",
        baseline="designer",
        odds_ratio=float(np.exp(mean)),
        credible_interval_95=np.exp([mean - 1.96 * sd, mean + 1.96 * sd]).tolist(),
        participants=int(df.person.nunique()),
        trials=len(rows),
    )


def ranking(scores, labels):
    scores = np.asarray(scores)
    labels = np.asarray(labels, dtype=bool)
    pos = int(labels.sum())
    neg = len(labels) - pos
    auc = None
    if pos and neg:
        auc = float((rankdata(scores)[labels].sum() - pos * (pos + 1) / 2) / (pos * neg))
    return dict(n=len(labels), positive=pos, auroc=auc)


def rank_pairs(rows, score):
    scores = [r[score] for r in rows]
    out = ranking(scores, [r["wrong_choice"] for r in rows])
    by_pair = defaultdict(list)
    for r in rows:
        by_pair[r["pair"]].append(r)
    x = [np.mean([r[score] for r in rr]) for rr in by_pair.values()]
    y = [np.mean([r["wrong_choice"] for r in rr]) for rr in by_pair.values()]
    out.update(
        directional_pairs=len(x),
        spearman=float(spearmanr(x, y).statistic) if len(set(x)) > 1 and len(set(y)) > 1 else None,
    )
    return out


def calibration(rows, total):
    bins = []
    for i in range(10):
        values = [(p, y) for p, y in rows if min(9, int(p * 10)) == i]
        if values:
            p, y = np.mean(values, axis=0)
            bins.append(dict(bin=i, n=len(values), predicted=float(p), observed=float(y)))
    curve = []
    for t in (0, 0.05, 0.1, 0.2, 0.3, 0.5, 0.75, 1.0):
        selected = [y for p, y in rows if p <= t]
        curve.append(
            dict(
                max_predicted_error=t,
                accepted=len(selected),
                coverage=len(selected) / total if total else None,
                observed_risk=sum(selected) / len(selected) if selected else None,
            )
        )
    return dict(
        answered_heldout=total,
        forecasted=len(rows),
        missing_forecasts=total - len(rows),
        ece=sum(b["n"] * abs(b["predicted"] - b["observed"]) for b in bins) / len(rows)
        if rows
        else None,
        bins=bins,
        coverage_risk=curve,
    )


def agreement(records, classes=("A", "B", "C", "D", "E", "indeterminate")):
    by_event = defaultdict(dict)
    raters = set()

    for row in records:
        event, rater, category = (row[k].strip() for k in ("event_id", "rater", "class"))
        if not event or not rater or category not in classes or rater in by_event[event]:
            raise ValueError("invalid recall rating or duplicate event/rater")
        by_event[event][rater] = category
        raters.add(rater)
    if len(raters) > 2:
        raise ValueError("agreement requires two independent rating columns")
    pairs = [tuple(d[r] for r in sorted(raters)) for d in by_event.values() if len(d) == 2]

    def kappa(pairs):
        n = len(pairs)
        if not n:
            return None
        left, right = map(Counter, zip(*pairs, strict=True))
        expected = sum(left[k] * right[k] for k in left)
        return (
            (n * sum(a == b for a, b in pairs) - expected) / (n * n - expected)
            if expected != n * n
            else None
        )

    matched = sum(a == b for a, b in pairs)
    return dict(
        raters=sorted(raters),
        events=len(by_event),
        paired=len(pairs),
        unpaired=len(by_event) - len(pairs),
        matches=matched,
        agreement_wilson95=wilson(matched, len(pairs)),
        kappa=kappa(pairs),
        class_kappa={k: kappa([(a == k, b == k) for a, b in pairs]) for k in classes},
        disagreements=sorted(e for e, d in by_event.items() if len(set(d.values())) == 2),
    )
