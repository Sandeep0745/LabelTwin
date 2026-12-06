"""Small-sample statistics for the benchmark (benchmark.md §6): raw x/n first, Wilson 95% CI, and
the rough 3/n upper bound when there are zero events. Never a bare percentage without n.

Cluster bootstrap (PROJECT.md §7, "use group/cluster-aware intervals"): faults injected into the
same base label, or pairs from the same change event, are not independent. Resampling whole
clusters gives an interval that reflects how many independent units there really are. Seeded, so
a rerun reproduces it exactly.
"""

import math
import random
from collections.abc import Mapping
from typing import Any

Z95 = 1.959963984540054


def wilson(x: int, n: int, z: float = Z95) -> tuple[float, float] | None:
    if n == 0:
        return None
    p = x / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def rate(x: int, n: int) -> dict[str, Any]:
    """{x, n, rate, ci95} plus 'upper_bound_3_over_n' when x == 0 (or x == n for the complement)."""
    ci = wilson(x, n)
    out: dict[str, Any] = {
        "x": x,
        "n": n,
        "rate": None if n == 0 else round(x / n, 4),
        "ci95": None if ci is None else [round(ci[0], 4), round(ci[1], 4)],
    }
    if n and x == 0:
        out["upper_bound_3_over_n"] = round(min(1.0, 3 / n), 4)
    return out


BOOTSTRAP_REPS = 2000
MIN_CLUSTERS = 5  # fewer clusters with any events: no interval, report the effective n instead


def _units_interval(rate_: float, k: int) -> list[float]:
    """Wilson 95% treating the result as k independent units at the observed rate."""
    z = Z95
    denom = 1 + z * z / k
    centre = (rate_ + z * z / (2 * k)) / denom
    half = z * math.sqrt(rate_ * (1 - rate_) / k + z * z / (4 * k * k)) / denom
    return [round(max(0.0, centre - half), 4), round(min(1.0, centre + half), 4)]


def cluster_bootstrap(
    clusters: Mapping[str, tuple[int, int]], seed: int, reps: int = BOOTSTRAP_REPS
) -> dict[str, Any]:
    """`clusters`: cluster id -> (x, n). Clusters with n == 0 carry no information and are
    dropped. Two intervals are computed and the WIDER envelope is reported:

    * percentile cluster bootstrap of sum(x)/sum(n) (`reps` resamples of whole clusters);
    * Wilson with each cluster counted as ONE independent unit at the observed rate.

    The bootstrap alone under-covers when events are rare (one miss in 192 gave an interval
    narrower than plain Wilson, 22 Nov) and collapses to a point when every item hits; the
    clusters-as-units interval guards both cases, so the result is never narrower than one
    that treats the clusters as the independent units.
    """
    used = {k: v for k, v in sorted(clusters.items()) if v[1] > 0}
    x = sum(v[0] for v in used.values())
    n = sum(v[1] for v in used.values())
    k = len(used)
    out: dict[str, Any] = {
        "x": x,
        "n": n,
        "rate": None if n == 0 else round(x / n, 4),
        "clusters": k,
        "largest_cluster_share": None if n == 0 else round(max(v[1] for v in used.values()) / n, 4),
        "method": None,
        "ci95": None,
    }
    if k < MIN_CLUSTERS:
        out["note"] = (
            f"only {k} cluster(s) contain these items: no interval is meaningful; "
            f"the effective independent n is {k}"
        )
        return out
    units = _units_interval(x / n, k)
    out["clusters_as_units_ci95"] = units
    if x in (0, n):
        # Every resample would give the same rate: the bootstrap adds nothing.
        out["ci95"] = units
        out["method"] = f"Wilson 95% with each of the {k} clusters as one unit (all-or-none result)"
        return out
    rng = random.Random(seed)  # noqa: S311  (reproducible resampling, not security)
    values = list(used.values())
    rates = []
    for _ in range(reps):
        draw = [values[rng.randrange(k)] for _ in range(k)]
        rates.append(sum(d[0] for d in draw) / sum(d[1] for d in draw))
    rates.sort()
    boot = [
        round(rates[int(0.025 * reps)], 4),
        round(rates[min(reps - 1, int(math.ceil(0.975 * reps)) - 1)], 4),
    ]
    out["bootstrap_ci95"] = boot
    out["ci95"] = [min(boot[0], units[0]), max(boot[1], units[1])]
    out["method"] = (
        f"wider of a percentile cluster bootstrap ({reps} resamples, seed {seed}) and Wilson "
        f"with each of the {k} clusters as one unit"
    )
    return out
