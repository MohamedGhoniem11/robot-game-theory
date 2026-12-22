# Creates all the figures and results: python run_member2.py
import csv
from fractions import Fraction
from pathlib import Path

import matplotlib
matplotlib.use("Agg")   # save the figures without opening them

from game.extensive import (draw_tree, full_tree, induced_normal_form, pure_nash, reduce_full_tree,
                            tree)
from game.mixed import (A2, B2, all_equilibria, br_col, br_row, expected_payoffs, expected_rounds,
                        mixed_nash_2x2, monte_carlo, outcome_probabilities, plot_br)
from game.payoffs import A, ACTIONS, B

ROOT = Path(__file__).resolve().parent
FIGURES, RESULTS = ROOT / "figures", ROOT / "results"


# Show a number as a fraction, like 2/7
def frac(x):
    return str(Fraction(float(x)).limit_denominator(1000))


# Save the rows in a CSV file
def write_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(rows)


# Table of all equilibria in the 3x3 and 2x2 games
def equilibria_rows():
    rows = [["game", "p(G)", "p(Y)", "p(S)", "q(G)", "q(Y)", "q(S)", "u1", "u2"]]
    for name, M1, M2 in (("3x3", A, B), ("2x2", A2, B2)):
        for s1, s2 in all_equilibria(M1, M2):
            pad = ["-"] * (len(ACTIONS) - len(s1))     # there is no S in the 2x2 game
            rows.append([name, *map(frac, s1), *pad, *map(frac, s2), *pad,
                         *map(frac, expected_payoffs(M1, M2, s1, s2))])
    return rows


# Table of a payoff matrix with its pure equilibria in the last row
def normal_form_rows(MA, MB, a_moves, b_plans):
    rows = [["A \\ B plan", *b_plans]]
    for i, a in enumerate(a_moves):
        rows.append([a, *(f"({x:.0f}, {y:.0f})" for x, y in zip(MA[i], MB[i]))])
    return rows + [["Pure NE", *(f"({a_moves[i]}, {b_plans[j]})" for i, j in pure_nash(MA, MB))]]


# Text summary of the mixed equilibrium
def mixed_lines():
    p, q = mixed_nash_2x2(A2, B2)
    u1, u2 = expected_payoffs(A2, B2, (p, 1 - p), (q, 1 - q))
    crash, rounds = monte_carlo(p, q)
    lines = [f"BR1(q={frac(x)}) = {sorted(br_row(x, A2))}   BR2(p={frac(x)}) = {sorted(br_col(x, B2))}"
             for x in (0.1, 2 / 7, 0.5)]
    lines += [f"Mixed NE: p = {frac(p)}, q = {frac(q)}", f"Expected payoffs: {frac(u1)}, {frac(u2)}"]
    lines += [f"P({k}) = {frac(v)} = {v:.2%}" for k, v in outcome_probabilities(p, q).items()]
    lines += [f"Expected rounds per conflict = {frac(expected_rounds(p, q))} = {expected_rounds(p, q):.3f}",
              f"Monte Carlo, 100,000 rounds: {crash:.2%} collisions per round, {rounds:.3f} rounds per conflict"]
    return lines


# Create everything and print the summary
def main():
    FIGURES.mkdir(exist_ok=True)
    RESULTS.mkdir(exist_ok=True)
    plot_br(FIGURES / "br_graph.png")
    draw_tree(FIGURES / "game_tree_perfect.png", True)
    draw_tree(FIGURES / "game_tree_imperfect.png", False)
    draw_tree(FIGURES / "game_tree_full.png", True, full_tree)
    equilibria = equilibria_rows()
    seen = normal_form_rows(*induced_normal_form(tree, True))
    unseen = normal_form_rows(*induced_normal_form(tree, False))
    full, no_s_plans, reduced = [normal_form_rows(*step) for step in reduce_full_tree()]
    write_csv(RESULTS / "equilibria.csv", equilibria)
    write_csv(RESULTS / "induced_normal_form.csv", seen)
    write_csv(RESULTS / "full_tree_3x27.csv", full)
    lines = mixed_lines()
    for title, rows in (("All equilibria (nashpy)", equilibria), ("B sees A's move (2x4)", seen),
                        ("B does not see A's move (2x2)", unseen),
                        ("Full tree with S: 3x27 matrix, pure NE only", full[-1:]),
                        ("Remove B's plans with S: 3x8", no_s_plans),
                        ("Remove A's row S and merge equal plans: 2x4", reduced)):
        lines += ["", title] + ["".join(f"{cell:<12}" for cell in row).rstrip() for row in rows]
    text = "\n".join(lines)
    (RESULTS / "member2_summary.txt").write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
