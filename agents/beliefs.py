
"""Best-response robot that uses a probability belief about its opponent."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import numpy as np

from agents.base import ACTIONS, Agent
from game.payoffs import A


def _validated_belief(theta: Iterable[float]) -> np.ndarray:
    belief = np.asarray(tuple(theta), dtype=float)
    if belief.shape != (len(ACTIONS),):
        raise ValueError(f"belief must have {len(ACTIONS)} probabilities in {ACTIONS} order")
    if not np.all(np.isfinite(belief)) or np.any(belief < 0):
        raise ValueError("belief probabilities must be finite and non-negative")
    if not np.isclose(float(belief.sum()), 1.0):
        raise ValueError("belief probabilities must sum to 1")
    return belief


def expected_payoff(payoff_matrix: np.ndarray, action: str, theta: Iterable[float]) -> float:
    """Return the expected score from an action against a belief distribution."""
    if action not in ACTIONS:
        raise ValueError(f"unknown action {action!r}; use one of {ACTIONS}")
    matrix = np.asarray(payoff_matrix, dtype=float)
    if matrix.shape != (len(ACTIONS), len(ACTIONS)):
        raise ValueError("payoff matrix must have one row and column per action")
    belief = _validated_belief(theta)
    return float(matrix[ACTIONS.index(action)] @ belief)


def br_to_belief(payoff_matrix: np.ndarray, theta: Iterable[float]) -> set[str]:
    """Return every action with the highest expected payoff."""
    belief = _validated_belief(theta)
    values = {
        action: expected_payoff(payoff_matrix, action, belief)
        for action in ACTIONS
    }
    best = max(values.values())
    return {action for action in ACTIONS if np.isclose(values[action], best)}


def choose_best_response(best_responses: set[str]) -> str:
    """Resolve ties consistently, preferring Yield when it is optimal."""
    if not best_responses:
        raise ValueError("best_responses must contain at least one action")
    if "Y" in best_responses:
        return "Y"
    return next(action for action in ACTIONS if action in best_responses)


class BeliefRobot(Agent):
    """Choose a best response to a fixed belief about the other robot."""

    name = "BeliefRobot"

    def __init__(self, theta: Iterable[float] = (0.2, 0.8, 0.0)) -> None:
        self.theta = tuple(float(value) for value in _validated_belief(theta))

    def act(self, obs: dict[str, Any]) -> str:
        del obs
        return choose_best_response(br_to_belief(A, self.theta))


__all__ = [
    "BeliefRobot",
    "br_to_belief",
    "choose_best_response",
    "expected_payoff",
]
