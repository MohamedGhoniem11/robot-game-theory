"""Action order and payoffs for the warehouse aisle game."""

from __future__ import annotations

import numpy as np


ACTIONS = ("G", "Y", "S")

# Rows are the first robot's action; columns are the second robot's action.
A = np.array(
    [
        [-10, 5, 3],
        [0, 1, 1],
        [-1, 0, 0],
    ],
    dtype=float,
)

# Same row and column order, storing the second robot's score.
B = np.array(
    [
        [-10, 0, -1],
        [5, 1, 0],
        [3, 1, 0],
    ],
    dtype=float,
)

PAYOFFS = {
    (action1, action2): (float(A[i, j]), float(B[i, j]))
    for i, action1 in enumerate(ACTIONS)
    for j, action2 in enumerate(ACTIONS)
}

__all__ = ["ACTIONS", "A", "B", "PAYOFFS"]

# Reduced 2x2 game after IESDS
A2 = A[:2, :2]
B2 = B[:2, :2]
CRASH_PENALTY = -10
