"""Best-response robot that learns action frequencies by opponent."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np

from agents.base import ACTIONS, Agent
from agents.beliefs import br_to_belief, choose_best_response
from game.payoffs import A


def _initial_action_counts(initial_counts: Sequence[int]) -> list[int]:
    values = tuple(initial_counts)
    if len(values) == 2:
        values += (0,)
    if len(values) != len(ACTIONS):
        raise ValueError("initial_counts must contain Go/Yield counts or Go/Yield/Slow counts")
    if any(not isinstance(value, (int, np.integer)) or value < 0 for value in values):
        raise ValueError("initial action counts must be non-negative integers")
    if sum(values) == 0:
        raise ValueError("initial action counts must have a positive total")
    return [int(value) for value in values]


class BeliefLearner(Agent):
    """Keep a separate action-frequency estimate for each opponent."""

    name = "BeliefLearner"

    def __init__(self, initial_counts: Sequence[int] = (1, 1)) -> None:
        self.initial_counts = _initial_action_counts(initial_counts)
        self.counts: dict[int, list[int]] = {}
        self._active_opponent_id: int | None = None

    def act(self, obs: dict[str, Any]) -> str:
        try:
            opponent_id = int(obs["opp_id"])
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError("observation must contain an integer 'opp_id'") from error
        self._active_opponent_id = opponent_id
        counts = self.counts.setdefault(opponent_id, self.initial_counts.copy())
        belief = np.asarray(counts, dtype=float) / sum(counts)
        return choose_best_response(br_to_belief(A, belief))

    def update(self, my_action: str, opp_action: str, payoff: float) -> None:
        del my_action, payoff
        if self._active_opponent_id is None:
            raise RuntimeError("act() must be called before update()")
        if opp_action not in ACTIONS:
            raise ValueError(f"unknown opponent action {opp_action!r}; use one of {ACTIONS}")
        self.counts[self._active_opponent_id][ACTIONS.index(opp_action)] += 1


__all__ = ["BeliefLearner"]

