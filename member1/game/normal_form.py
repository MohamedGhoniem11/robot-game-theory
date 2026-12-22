"""Static analysis (Lectures 2, 4, 5, 6). Run: python -m game.normal_form"""
import itertools
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np

from game.payoffs import A, B, A2, ACTIONS


def _view(M, axis):
    """axis=0: rows of M (row player). axis=1: columns of M (column player)."""
    return M if axis == 0 else M.T


def is_strictly_dominated(M, i, axis=0):
    X = _view(M, axis)
    return any(np.all(X[k] > X[i]) for k in range(len(X)) if k != i)


def is_weakly_dominated(M, i, axis=0):
    X = _view(M, axis)
    return any(np.all(X[k] >= X[i]) and np.any(X[k] > X[i])
               for k in range(len(X)) if k != i)


def dominated_by_mixed(M, i, axis=0, grid=101):
    """Return (k, l, p) if p*k + (1-p)*l strictly dominates i, else None.
    Checks mixes of two strategies, which is enough for a 3x3 game."""
    X = _view(M, axis)
    others = [k for k in range(len(X)) if k != i]
    for k, l in itertools.combinations(others, 2):
        for p in np.linspace(0, 1, grid)[1:-1]:
            if np.all(p * X[k] + (1 - p) * X[l] > X[i]):
                return (k, l, float(p))
    return None


def iesds(A, B):
    rows, cols, log = list(range(A.shape[0])), list(range(A.shape[1])), []
    changed = True
    while changed:
        changed = False
        for r in rows[:]:
            if is_strictly_dominated(A[np.ix_(rows, cols)], rows.index(r), 0):
                rows.remove(r); log.append(("row", r)); changed = True
        for c in cols[:]:
            if is_strictly_dominated(B[np.ix_(rows, cols)], cols.index(c), 1):
                cols.remove(c); log.append(("col", c)); changed = True
    return rows, cols, log


def best_responses(A, B):
    br_row = {j: set(np.flatnonzero(np.isclose(A[:, j], A[:, j].max())).tolist())
              for j in range(A.shape[1])}
    br_col = {i: set(np.flatnonzero(np.isclose(B[i], B[i].max())).tolist())
              for i in range(A.shape[0])}
    return br_row, br_col


def pure_nash(A, B):
    br_row, br_col = best_responses(A, B)
    return [(i, j) for i in range(A.shape[0]) for j in range(A.shape[1])
            if i in br_row[j] and j in br_col[i]]


def dominance_report(A, B):
    lines = []
    for title, MA, MB in [("3x3 game", A, B), ("2x2 reduced game", A[:2, :2], B[:2, :2])]:
        lines.append(f"== {title} ==")
        for player, M, axis in [(1, MA, 0), (2, MB, 1)]:
            undominated = []
            for i in range(M.shape[axis]):
                strict = is_strictly_dominated(M, i, axis)
                weak = is_weakly_dominated(M, i, axis)
                mix = dominated_by_mixed(M, i, axis)
                text = "none"
                if mix:
                    k, l, p = mix
                    text = f"{p:.2f}*{ACTIONS[k]} + {1-p:.2f}*{ACTIONS[l]}"
                lines.append(f"Robot {player} {ACTIONS[i]}: strictly={strict}, "
                             f"weakly={weak}, dominating mix={text}")
                if not strict and mix is None:
                    undominated.append(ACTIONS[i])
            lines.append(f"UD{player} = {undominated}")
    rows, cols, _ = iesds(A, B)
    lines.append(f"Rationalizable: R1={[ACTIONS[r] for r in rows]}, "
                 f"R2={[ACTIONS[c] for c in cols]}")
    return "\n".join(lines)


def iesds_report(A, B):
    rows, cols, log = iesds(A, B)
    lines = [f"Eliminate {'Robot 1' if s == 'row' else 'Robot 2'} strategy {ACTIONS[i]}"
             for s, i in log]
    lines.append(f"Survivors: {[ACTIONS[r] for r in rows]} x {[ACTIONS[c] for c in cols]}")
    lines.append("Pure NE: " + ", ".join(
        f"({ACTIONS[i]},{ACTIONS[j]}) payoffs ({A[i, j]:g},{B[i, j]:g})"
        for i, j in pure_nash(A, B)))
    return "\n".join(lines)


def plot_heatmap(A, B, path):
    from matplotlib.lines import Line2D
    br_row, _ = best_responses(A, B)
    names = ["Go", "Yield", "Slow"]
    fig, ax = plt.subplots(figsize=(6.4, 5.6))
    im = ax.imshow(A, cmap=matplotlib.colors.ListedColormap(plt.cm.Blues(np.linspace(0.25, 1, 256))))
    for i in range(3):
        for j in range(3):
            ax.text(j, i, f"{A[i, j]:g}", ha="center", va="center", fontsize=18,
                    color="white" if A[i, j] > -5 else "#1a1a1a")
    for j, best in br_row.items():
        for i in best:
            ax.add_patch(Rectangle((j - .45, i - .45), .9, .9, fill=False,
                                   ec="#f28e2b", lw=3.5))
    for i, j in pure_nash(A, B):
        ax.plot(j + .29, i - .29, "*", ms=18, color="#f28e2b", mec="white")
    ax.set_xticks(range(3), names, fontsize=12)
    ax.set_yticks(range(3), names, fontsize=12)
    ax.set_xticks(np.arange(-.5, 3), minor=True)
    ax.set_yticks(np.arange(-.5, 3), minor=True)
    ax.grid(which="minor", color="white", lw=3)
    ax.tick_params(which="both", length=0)
    ax.spines[:].set_visible(False)
    ax.set_xlabel("Robot 2 action", fontsize=12, labelpad=8)
    ax.set_ylabel("Robot 1 action", fontsize=12, labelpad=8)
    ax.set_title("Robot 1 Payoff Matrix", fontsize=15, fontweight="bold", pad=14)
    fig.colorbar(im, ax=ax, shrink=.8, label="Payoff").outline.set_visible(False)
    handles = [Line2D([], [], ls="", marker="s", ms=13, mfc="none", mec="#f28e2b",
                      mew=2.5, label="Best response"),
               Line2D([], [], ls="", marker="*", ms=15, color="#f28e2b",
                      label="Pure Nash equilibrium")]
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(.5, -.15),
              ncol=2, frameon=False)
    fig.savefig(path, dpi=300, bbox_inches="tight"); plt.close(fig)


def variant_report(crash=-50):
    """Generality demo: fragile goods. Works on a copy; payoffs.py is untouched."""
    Av = A.copy(); Av[0, 0] = crash
    Bv = Av.T.copy()
    q = 4 / (4 + abs(crash))
    return (f"Collision payoff = {crash}\n" + iesds_report(Av, Bv) +
            f"\nMixed NE: P(G) = {q:.4f}, collision probability = {q*q:.4%}"
            f"\nOriginal (-10): P(G) = {2/7:.4f}, collision probability = {4/49:.4%}")


def hand_vs_code():
    """Hand results (typed from the derivations) next to the code results."""
    names = lambda idx: "{" + ",".join(ACTIONS[i] for i in idx) + "}"
    br_row, _ = best_responses(A, B)
    rows, cols, _ = iesds(A, B)
    items = [("Strictly dominated (Robot 1)", "{S}",
              names([i for i in range(3) if is_strictly_dominated(A, i)])),
             ("Rationalizable R1", "{G,Y}", names(rows)),
             ("Rationalizable R2", "{G,Y}", names(cols)),
             ("BR1(G)", "{Y}", names(br_row[0])),
             ("BR1(Y)", "{G}", names(br_row[1])),
             ("BR1(S)", "{G}", names(br_row[2])),
             ("Pure NE", "(G,Y) (Y,G)",
              " ".join(f"({ACTIONS[i]},{ACTIONS[j]})" for i, j in pure_nash(A, B)))]
    return "result,by_hand,by_code,match\n" + "\n".join(
        f'"{n}","{h}","{c}",{h == c}' for n, h, c in items)


def main():
    Path("results").mkdir(exist_ok=True); Path("figures").mkdir(exist_ok=True)
    outputs = {"results/dominance_checks.txt": dominance_report(A, B),
               "results/iesds_log.txt": iesds_report(A, B),
               "results/variant_fragile.txt": variant_report(),
               "results/hand_vs_code.csv": hand_vs_code()}
    for path, text in outputs.items():
        Path(path).write_text(text + "\n")
        print(f"--- {path}\n{text}")
    plot_heatmap(A, B, "figures/payoff_heatmap.png")


if __name__ == "__main__":
    main()
