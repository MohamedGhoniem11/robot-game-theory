# Game trees for the case where Robot A reaches the aisle first
import itertools

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np

from game.payoffs import A, ACTIONS, B

# Full tree with Go, Yield and Slow, payoffs are written as (A, B)
full_tree = {"player": "A", "moves": {
    a: {"player": "B", "moves": {b: (int(A[i, j]), int(B[i, j])) for j, b in enumerate(ACTIONS)}}
    for i, a in enumerate(ACTIONS)}}

# Smaller tree without Slow
tree = {"player": "A", "moves": {
    "G": {"player": "B", "moves": {"G": (-10, -10), "Y": (5, 0)}},
    "Y": {"player": "B", "moves": {"G": (0, 5), "Y": (1, 1)}}}}


# Turn the tree into a payoff matrix
def induced_normal_form(tree, perfect_info=True):
    a_moves = list(tree["moves"])
    b_moves = list(tree["moves"][a_moves[0]]["moves"])
    # If B sees A's move it can plan a different action for each one, otherwise only one action
    if perfect_info:
        b_plans = list(itertools.product(b_moves, repeat=len(a_moves)))
        labels = ["".join(plan) for plan in b_plans]
    else:
        b_plans, labels = [(b,) * len(a_moves) for b in b_moves], b_moves
    A_ext = np.zeros((len(a_moves), len(b_plans)))
    B_ext = np.zeros_like(A_ext)
    for i, a in enumerate(a_moves):
        for j, plan in enumerate(b_plans):
            A_ext[i, j], B_ext[i, j] = tree["moves"][a]["moves"][plan[i]]
    return A_ext, B_ext, a_moves, labels


# Keep the cells where neither robot wants to change its choice
def pure_nash(A, B):
    return [(i, j) for i in range(A.shape[0]) for j in range(A.shape[1])
            if A[i, j] == A[:, j].max() and B[i, j] == B[i, :].max()]


# Take Slow out of the full tree step by step: 3x27, then 3x8, then 2x4
# For B, a plan with S is never better than the same plan with Y
# After that, S is never better than Y for A either
def reduce_full_tree():
    MA, MB, moves, plans = induced_normal_form(full_tree)
    steps = [(MA, MB, moves, plans)]
    keep = [j for j, plan in enumerate(plans) if "S" not in plan]
    MA, MB, plans = MA[:, keep], MB[:, keep], [plans[j] for j in keep]
    steps.append((MA, MB, moves, plans))
    # A never plays S now, so B's third letter doesn't matter and GGG, GGY both become GG
    keep = [j for j, plan in enumerate(plans) if plan[2] == "G"]
    steps.append((MA[:2, keep], MB[:2, keep], moves[:2], [plans[j][:2] for j in keep]))
    return steps


# Work out where every node, branch and payoff goes in the drawing
def tree_layout(tree):
    n = len(tree["moves"])
    pos, names, edges, payoffs = {"a": (0, 2)}, {"a": "a\nRobot A"}, {}, {}
    for i, (a_move, node) in enumerate(tree["moves"].items()):
        name, x = "bcd"[i], 2 * n * (i - (n - 1) / 2)
        pos[name], names[name], edges["a", name] = (x, 1), f"{name}\nRobot B", a_move
        for j, (b_move, payoff) in enumerate(node["moves"].items()):
            end = a_move + b_move
            pos[end], edges[name, end] = (x + 2 * (j - (n - 1) / 2), 0), b_move
            payoffs[end] = payoff
    return pos, names, edges, payoffs


# Draw the tree, with a dashed line if B can't see A's move
def draw_tree(path, perfect_info=True, tree=tree):
    pos, names, edges, payoffs = tree_layout(tree)
    graph = nx.Graph(list(edges))
    fig, ax = plt.subplots(figsize=(8 if len(payoffs) == 4 else 14, 5.5))
    nx.draw_networkx_edges(graph, pos, ax=ax)
    if not perfect_info:
        b_nodes = list(names)[1:]
        ax.plot([pos[b_nodes[0]][0], pos[b_nodes[-1]][0]], [1, 1], "k--", zorder=0)
        ax.text((pos["b"][0] + pos["c"][0]) / 2, 1.05, "information set", ha="center")
    nx.draw_networkx_nodes(graph, pos, list(names), node_size=2600, node_color="white",
                           edgecolors="black", ax=ax)
    nx.draw_networkx_nodes(graph, pos, list(payoffs), node_size=50, node_color="black", ax=ax)
    nx.draw_networkx_labels(graph, pos, names, font_size=9, ax=ax)
    nx.draw_networkx_edge_labels(graph, pos, edges, rotate=False, font_size=11, ax=ax)
    for end, (u_a, u_b) in payoffs.items():
        ax.text(pos[end][0], -0.12, f"({u_a}, {u_b})", ha="center", va="top")
    ax.set_title(f"{'Perfect' if perfect_info else 'Imperfect'} information: payoffs (A, B)")
    ax.set_ylim(-0.35, 2.3)
    ax.axis("off")
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
