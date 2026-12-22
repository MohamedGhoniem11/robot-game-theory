"""The hand-computed 6-row example (derivation D8)."""
import pandas as pd
import pytest

from sim.metrics import compute_metrics

# conflict, round, a1, a2, u1, u2, wait1, wait2, collision
ROWS = [(1, 1, "Y", "Y", 1, 1, 1, 1, 0),
        (1, 2, "G", "Y", 5, 0, 0, 1, 0),
        (2, 1, "G", "G", -10, -10, 0, 0, 1),
        (3, 1, "Y", "G", 0, 5, 1, 0, 0),
        (4, 1, "Y", "Y", 1, 1, 1, 1, 0),
        (4, 2, "Y", "G", 0, 5, 1, 0, 0)]


def test_hand_example():
    log = pd.DataFrame(ROWS, columns=["conflict", "rounds", "a1", "a2", "u1", "u2",
                                      "wait1", "wait2", "collision"])
    m = compute_metrics(log, tasks_completed=3, ticks=60)
    expected = {"collision_rate_round": 1 / 6, "collision_rate_conflict": 1 / 4,
                "rounds_per_conflict": 1.5, "mean_wait": 0.875,
                "mean_payoff": -1 / 12, "g_freq_robot1": 2 / 6,
                "g_freq_robot2": 3 / 6, "g_freq": 5 / 12, "throughput": 50}
    for name, value in expected.items():
        assert m[name] == pytest.approx(value), name
