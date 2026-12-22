"""Concrete robot policies and the factory used by experiment runs."""

from __future__ import annotations

from typing import Any

import numpy as np

from agents.base import Agent
from agents.beliefs import BeliefRobot
from agents.learning import BeliefLearner


class AlwaysGo(Agent):
    name = "AlwaysGo"

    def act(self, obs: dict[str, Any]) -> str:
        del obs
        return "G"


class AlwaysYield(Agent):
    name = "AlwaysYield"

    def act(self, obs: dict[str, Any]) -> str:
        del obs
        return "Y"


class MixedNE(Agent):
    """Independently choose the mixed equilibrium action each round."""

    name = "MixedNE"

    def __init__(self, seed: int = 0, robot_id: int = 0) -> None:
        if seed < 0 or robot_id < 0:
            raise ValueError("seed and robot_id must be non-negative")
        self.rng = np.random.default_rng(np.random.SeedSequence([seed, robot_id]))

    def act(self, obs: dict[str, Any]) -> str:
        del obs
        return "G" if self.rng.random() < 2 / 7 else "Y"


class FCFSRobot(Agent):
    """Follow the guide’s conditional YG plan; use robot ID for simultaneous ties."""

    name = "FCFSRobot"

    def __init__(self, robot_id: int) -> None:
        self.robot_id = int(robot_id)

    def act(self, obs: dict[str, Any]) -> str:
        arrived_first = obs.get("arrived_first")
        if arrived_first is True:
            return "G"
        if arrived_first is False:
            return "G" if obs.get("opp_action") == "Y" else "Y"
        try:
            opponent_id = int(obs["opp_id"])
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError("observation must contain an integer 'opp_id' for arrival ties") from error
        return "G" if self.robot_id < opponent_id else "Y"


def create_agent(policy: str, robot_id: int, seed: int = 0, **options: Any) -> Agent:
    """Create one of the six policies named in the experiment plan."""
    if policy == "AlwaysGo":
        return AlwaysGo(**options)
    if policy == "AlwaysYield":
        return AlwaysYield(**options)
    if policy == "MixedNE":
        return MixedNE(seed=seed, robot_id=robot_id, **options)
    if policy == "BeliefRobot":
        theta = options.pop("theta", None)
        greedy_share = options.pop("greedy_share", None)
        if options:
            unknown = ", ".join(sorted(options))
            raise TypeError(f"unexpected BeliefRobot option(s): {unknown}")
        if theta is not None and greedy_share is not None:
            raise TypeError("pass either theta or greedy_share, not both")
        if greedy_share is not None:
            share = float(greedy_share)
            if not 0 <= share <= 1:
                raise ValueError("greedy_share must be between 0 and 1")
            theta = (share, 1 - share, 0.0)
        return BeliefRobot() if theta is None else BeliefRobot(theta=theta)
    if policy == "BeliefLearner":
        return BeliefLearner(**options)
    if policy == "FCFSRobot":
        return FCFSRobot(robot_id=robot_id, **options)
    raise ValueError(
        f"unknown policy {policy!r}; choose AlwaysGo, AlwaysYield, MixedNE, "
        "BeliefRobot, BeliefLearner, or FCFSRobot"
    )


__all__ = [
    "AlwaysGo",
    "AlwaysYield",
    "BeliefLearner",
    "BeliefRobot",
    "FCFSRobot",
    "MixedNE",
    "create_agent",
]

