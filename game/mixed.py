# Mixed strategies and the mixed Nash equilibrium of the 2x2 game
import matplotlib.pyplot as plt
import nashpy as nash
import numpy as np

from game.payoffs import A, B

A2, B2 = A[:2, :2], B[:2, :2]   # the game without Slow


# Pick the action that pays more, or both if they pay the same
def best_actions(u_g, u_y):
    if np.isclose(u_g, u_y):
        return {"G", "Y"}
    return {"G"} if u_g > u_y else {"Y"}


# Best response of Robot 1 when Robot 2 goes with probability q
def br_row(q, A2):
    u_g = A2[0, 0] * q + A2[0, 1] * (1 - q)
    u_y = A2[1, 0] * q + A2[1, 1] * (1 - q)
    return best_actions(u_g, u_y)


# Best response of Robot 2 when Robot 1 goes with probability p
def br_col(p, B2):
    u_g = B2[0, 0] * p + B2[1, 0] * (1 - p)
    u_y = B2[0, 1] * p + B2[1, 1] * (1 - p)
    return best_actions(u_g, u_y)


# Find p and q that make Go and Yield pay the same for each robot
def mixed_nash_2x2(A, B):
    q = (A[1, 1] - A[0, 1]) / (A[0, 0] - A[1, 0] - A[0, 1] + A[1, 1])
    p = (B[1, 1] - B[1, 0]) / (B[0, 0] - B[0, 1] - B[1, 0] + B[1, 1])
    return p, q


# Average payoff of each robot when both of them mix
def expected_payoffs(A, B, sigma1, sigma2):
    s1, s2 = np.asarray(sigma1), np.asarray(sigma2)
    return s1 @ A @ s2, s1 @ B @ s2


# Chance of each of the four outcomes
def outcome_probabilities(p, q):
    return {"GG": p * q, "GY": p * (1 - q), "YG": (1 - p) * q, "YY": (1 - p) * (1 - q)}


# Average number of rounds until a robot goes (if both yield, they try again)
def expected_rounds(p, q):
    return 1 / (1 - (1 - p) * (1 - q))


# Let nashpy find every equilibrium, to double check our own answer
def all_equilibria(A, B):
    return list(nash.Game(A, B).support_enumeration())


# Play many random rounds and measure the collisions and the conflict length
def monte_carlo(p, q, rounds=100_000, seed=0):
    rng = np.random.default_rng(seed)
    go1, go2 = rng.random(rounds) < p, rng.random(rounds) < q
    conflicts_ended = (go1 | go2).sum()      # it ends once a robot goes
    return (go1 & go2).mean(), rounds / conflicts_ended


# Draw both best responses, the equilibria are where the lines meet
def plot_br(path):
    p, q = mixed_nash_2x2(A2, B2)
    fig, ax = plt.subplots(figsize=(6.5, 6))
    ax.plot([1, 1, 0, 0], [0, q, q, 1], color="#2a78d6", lw=2.5, label="BR1(q)")
    ax.plot([0, p, p, 1], [1, 1, 0, 0], color="#eb6834", lw=2.5, ls="--", label="BR2(p)")
    points = [(1, 0, "(1, 0)", (-10, 12), "right"), (0, 1, "(0, 1)", (10, -20), "left"),
              (p, q, "(2/7, 2/7)", (10, 12), "left")]
    for x, y, text, offset, align in points:
        ax.plot(x, y, "o", color="black", ms=9, zorder=3)
        ax.annotate(text, (x, y), xytext=offset, textcoords="offset points", ha=align)
    ax.set_xticks([0, p, 1], ["0", "2/7", "1"])
    ax.set_yticks([0, q, 1], ["0", "2/7", "1"])
    ax.set(xlabel="p = probability Robot 1 plays G", ylabel="q = probability Robot 2 plays G",
           title="BR1(q) and BR2(p): three Nash equilibria")
    ax.legend(loc="center right")
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
