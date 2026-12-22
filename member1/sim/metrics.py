"""Metrics on the raw logs: one row per conflict ROUND.

Agreed meaning of the columns (confirm with Member 4):
  rounds   = round number inside the conflict (1, 2, 3, ...)
  wait1/2  = ticks that robot waited in this round
  policy1/2, a1/a2, u1/u2 belong to id1/id2
"""
import numpy as np
from scipy import stats

COLUMNS = ["exp", "seed", "tick", "aisle", "id1", "id2", "policy1", "policy2", "a1", "a2",
           "u1", "u2", "wait1", "wait2", "collision", "sequential", "rounds"]


def _ratio(a, b):
    return a / b if b else float("nan")


def compute_metrics(log, tasks_completed=None, ticks=None):
    n_rounds = len(log)
    n_conflicts = int((log["rounds"] == 1).sum())
    collisions = int(log["collision"].sum())
    g1, g2 = int((log["a1"] == "G").sum()), int((log["a2"] == "G").sum())
    out = {
        "collision_rate_round": _ratio(collisions, n_rounds),
        "collision_rate_conflict": _ratio(collisions, n_conflicts),
        "rounds_per_conflict": _ratio(n_rounds, n_conflicts),
        "mean_wait": _ratio(log["wait1"].sum() + log["wait2"].sum(), 2 * n_conflicts),
        "mean_payoff": _ratio(log["u1"].sum() + log["u2"].sum(), 2 * n_rounds),
        "g_freq_robot1": _ratio(g1, n_rounds),
        "g_freq_robot2": _ratio(g2, n_rounds),
        "g_freq": _ratio(g1 + g2, 2 * n_rounds),
    }
    out["throughput"] = (float("nan") if tasks_completed is None or not ticks
                         else tasks_completed / ticks * 1000)
    return {k: float(v) for k, v in out.items()}


def mean_ci(values):
    """Mean, std and 95% CI half-width across seeds (t distribution)."""
    x = np.asarray(values, dtype=float)
    x = x[~np.isnan(x)]
    if len(x) == 0:
        return float("nan"), float("nan"), float("nan")
    if len(x) == 1:
        return float(x[0]), 0.0, float("nan")
    s = x.std(ddof=1)
    half = stats.t.ppf(0.975, len(x) - 1) * s / np.sqrt(len(x))
    return float(x.mean()), float(s), float(half)
