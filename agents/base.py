"""Shared interface for warehouse decision policies."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, ClassVar


ACTIONS = ("G", "Y", "S")


class Agent(ABC):
    """A robot policy that chooses an action and receives round feedback."""

    name: ClassVar[str] = "Agent"

    @abstractmethod
    def act(self, obs: dict[str, Any]) -> str:
        """Choose Go, Yield, or Slow creep from the current observation."""

    def update(self, my_action: str, opp_action: str, payoff: float) -> None:
        """Receive the result of one decision round, if the policy needs it."""


__all__ = ["ACTIONS", "Agent"]
