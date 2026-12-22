"""Summaries, E1-E5 figures and theory vs simulation.
Real data:  python -m analysis.analyze
Fake data:  python -m analysis.analyze --logs fake_results --out fake_output
"""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from sim.metrics import COLUMNS, compute_metrics, mean_ci


def split_exp(name):
    """Member 4 encodes the condition in exp, e.g. E2_MixedNE_0.20 or E3_greedy_0.3."""
    exp, _, rest = str(name).partition("_")
    param = rest.rsplit("_", 1)[-1] if exp in ("E2", "E3", "E4") else "0"
    return exp, param


def add_param(df):
    parts = df["exp"].map(split_exp)
    df["exp"] = parts.str[0]
    df["param"] = parts.str[1]
    return df


def waits_per_round(df):
    """Member 4 logs wait1/2 as ticks since arrival (cumulative).
    metrics.py and D8 expect ticks added in each round, so take differences."""
    start = (df["rounds"] == 1)
    keys = [df[c] for c in ["exp", "param", "seed", "aisle", "id1", "id2", "policy1", "policy2"]]
    conflict = start.astype(int).groupby(keys).cumsum()
    for col in ["wait1", "wait2"]:
        step = df.groupby(keys + [conflict])[col].diff()
        df[col] = step.fillna(df[col])
    return df


def load(logs, exp):
    path = logs / f"encounters_{exp}.csv"
    if not path.exists():
        print(f"skip {exp}: {path} not found")
        return None
    df = pd.read_csv(path)
    missing = [c for c in COLUMNS if c not in df.columns]
    if missing:
        raise SystemExit(f"{path} is missing columns: {missing}")
    return waits_per_round(add_param(df))


def load_info(logs):
    path = logs / "delivery_summary.csv"
    if not path.exists():
        print("delivery_summary.csv not found: throughput will be empty")
        return None
    info = add_param(pd.read_csv(path))
    info["policy"] = info["policies"]
    return info


def summarize(df, exp, info):
    # E3 is a mixed fleet, so its condition is the greedy share only
    keys = ["param"] if exp == "E3" else ["policy1", "param"]
    per_seed = []
    for key, g in df.groupby(keys + ["seed"]):
        cond = dict(zip(keys + ["seed"], key))
        tasks = ticks = None
        if info is not None:
            m = info[(info.exp == exp) & (info.seed == cond["seed"]) & (info.param == cond["param"])]
            if "policy1" in cond:
                m = m[m.policy == cond["policy1"]]
            if len(m) == 1:
                tasks, ticks = m.tasks_completed.iloc[0], m.ticks.iloc[0]
        per_seed.append({**cond, **compute_metrics(g, tasks, ticks)})
    per_seed = pd.DataFrame(per_seed)
    rows = []
    for key, g in per_seed.groupby(keys):
        cond = dict(zip(keys, key))
        for metric in [c for c in per_seed.columns if c not in keys + ["seed"]]:
            mean, std, half = mean_ci(g[metric])
            rows.append({**cond, "metric": metric, "mean": mean, "std": std,
                         "ci_low": mean - half, "ci_high": mean + half, "ci_half": half})
    return pd.DataFrame(rows)


def save(fig, path, fake):
    if fake:
        fig.text(.5, .5, "FAKE DATA", fontsize=50, alpha=.2, ha="center", va="center", rotation=30)
    fig.tight_layout(); fig.savefig(path, dpi=200); plt.close(fig)


def pick(s, metric):
    return s[s.metric == metric]


def fig_e1(s, path, fake):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    for ax, metric, label in zip(axes, ["collision_rate_round", "throughput"],
                                 ["Collision rate per round", "Tasks per 1000 ticks"]):
        d = pick(s, metric)
        ax.bar(d.policy1, d["mean"], yerr=d.ci_half.fillna(0), capsize=4)
        ax.set_ylabel(label); ax.tick_params(axis="x", rotation=30)
    save(fig, path, fake)


def fig_lines(s, path, fake, xlabel, mark=None):
    d = pick(s, "collision_rate_round").copy()
    d["x"] = d.param.astype(float)
    if "policy1" not in d:
        d["policy1"] = "mixed fleet"
    fig, ax = plt.subplots(figsize=(7, 4))
    for name, g in d.groupby("policy1"):
        g = g.sort_values("x")
        ax.errorbar(g.x, g["mean"], yerr=g.ci_half.fillna(0), marker="o", capsize=3, label=name)
    if mark:
        ax.axvline(mark, ls="--", color="gray", label="2/7")
    ax.set_xlabel(xlabel); ax.set_ylabel("Collision rate per round"); ax.legend()
    save(fig, path, fake)


def fig_e4(df, path, fake, window=500):
    fig, axes = plt.subplots(2, 1, figsize=(8, 6), sharex=True)
    for name, g in df.groupby("param"):
        t = g.assign(g=((g.a1 == "G").astype(int) + (g.a2 == "G").astype(int)) / 2)
        t = t.groupby("tick")[["collision", "g"]].mean()
        r = t.rolling(window, min_periods=50).mean()
        label = {"same": "start (1,1)", "different": "start (1,3)"}.get(name, name)
        axes[0].plot(r.index, r.collision, label=label)
        axes[1].plot(r.index, r.g, label=label)
    axes[1].axhline(2 / 7, ls="--", color="gray", label="2/7")
    axes[0].set_ylabel("Rolling collision rate"); axes[1].set_ylabel("Frequency of G")
    axes[1].set_xlabel("Tick"); axes[0].legend(); axes[1].legend()
    save(fig, path, fake)


def theory_vs_sim(df):
    d = df[(df.sequential == 0) & (df.policy1 == "MixedNE") & (df.policy2 == "MixedNE")]
    seeds = pd.DataFrame([compute_metrics(g) for _, g in d.groupby("seed")])
    theory = {"collision_rate_round": 4 / 49, "collision_rate_conflict": 1 / 6,
              "rounds_per_conflict": 49 / 24, "mean_payoff": 5 / 7, "g_freq": 2 / 7}
    rows = []
    for metric, value in theory.items():
        mean, _, half = mean_ci(seeds[metric])
        rows.append({"metric": metric, "theory": value, "sim_mean": mean,
                     "ci_low": mean - half, "ci_high": mean + half,
                     "inside_ci": mean - half <= value <= mean + half})
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--logs", default="results")
    ap.add_argument("--out", default=".")
    args = ap.parse_args()
    logs, out = Path(args.logs), Path(args.out)
    fake = (logs / "FAKE").exists()
    res, figs = out / "results", out / "figures"
    res.mkdir(parents=True, exist_ok=True); figs.mkdir(parents=True, exist_ok=True)

    info = load_info(logs)

    for exp in ["E1", "E2", "E3", "E4", "E5"]:
        df = load(logs, exp)
        if df is None:
            continue
        s = summarize(df, exp, info)
        s.to_csv(res / f"summary_{exp}.csv", index=False)
        if exp == "E1":
            fig_e1(s, figs / "E1_policy_bars.png", fake)
        elif exp == "E2":
            fig_lines(s, figs / "E2_load_sweep.png", fake, "Task arrival rate (lambda)")
        elif exp == "E3":
            fig_lines(s, figs / "E3_greedy_share.png", fake, "Greedy share", mark=2 / 7)
        elif exp == "E4":
            fig_e4(df, figs / "E4_learning.png", fake)
        else:
            table = theory_vs_sim(df)
            table.to_csv(res / "theory_vs_sim.csv", index=False)
            print(table.to_string(index=False))
    print("Done" + (" (FAKE DATA)" if fake else ""))


if __name__ == "__main__":
    main()
