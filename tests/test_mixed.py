# Checks the mixed equilibrium against the answers solved by hand
import numpy as np
import pytest

from game.mixed import (A2, B2, all_equilibria, br_col, br_row, expected_payoffs, expected_rounds,
                        mixed_nash_2x2, monte_carlo, outcome_probabilities)
from game.payoffs import A, B

CASES = [(0.1, {"G"}), (2 / 7, {"G", "Y"}), (0.5, {"Y"})]
MIX = (2 / 7, 5 / 7)


@pytest.mark.parametrize("prob, best", CASES)
def test_best_responses(prob, best):
    assert br_row(prob, A2) == best and br_col(prob, B2) == best


def test_mixed_ne():
    assert mixed_nash_2x2(A2, B2) == pytest.approx((2 / 7, 2 / 7))


def test_expected_payoffs():
    assert expected_payoffs(A2, B2, MIX, MIX) == pytest.approx((5 / 7, 5 / 7))


def test_outcome_probabilities():
    assert list(outcome_probabilities(2 / 7, 2 / 7).values()) == pytest.approx(
        [4 / 49, 10 / 49, 10 / 49, 25 / 49])


def test_expected_rounds():
    assert expected_rounds(2 / 7, 2 / 7) == pytest.approx(49 / 24)


@pytest.mark.parametrize("M1, M2", [(A, B), (A2, B2)])
def test_nashpy_finds_the_same_three_equilibria(M1, M2):
    found = sorted((s1[0], s2[0]) for s1, s2 in all_equilibria(M1, M2))
    assert np.allclose(found, [(0, 1), (2 / 7, 2 / 7), (1, 0)])


def test_slow_is_never_in_an_equilibrium():
    assert all(s1[2] == 0 and s2[2] == 0 for s1, s2 in all_equilibria(A, B))


def test_monte_carlo():
    crash, rounds = monte_carlo(2 / 7, 2 / 7)
    assert crash == pytest.approx(4 / 49, abs=0.004) and rounds == pytest.approx(49 / 24, abs=0.03)
