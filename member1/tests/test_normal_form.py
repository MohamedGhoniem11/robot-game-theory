import nashpy as nash
import numpy as np

from game.normal_form import (best_responses, dominated_by_mixed, iesds,
                              is_strictly_dominated, is_weakly_dominated, pure_nash)
from game.payoffs import A, A2, B, B2


def test_strict_dominance():
    for M, axis in [(A, 0), (B, 1)]:
        assert [is_strictly_dominated(M, i, axis) for i in range(3)] == [False, False, True]


def test_iesds_and_pure_ne():
    rows, cols, _ = iesds(A, B)
    assert rows == [0, 1] and cols == [0, 1]
    assert pure_nash(A, B) == [(0, 1), (1, 0)]


def test_best_responses():
    br_row, br_col = best_responses(A, B)
    assert br_row == br_col == {0: {1}, 1: {0}, 2: {0}}


def test_no_weak_or_mixed_dominance_in_2x2():
    for M, axis in [(A2, 0), (B2, 1)]:
        for i in range(2):
            assert not is_weakly_dominated(M, i, axis)
            assert dominated_by_mixed(M, i, axis) is None


def test_mixed_dominance_3x3():
    assert dominated_by_mixed(A, 0, 0) is None
    assert dominated_by_mixed(A, 1, 0) is None
    k, l, p = dominated_by_mixed(A, 2, 0)
    assert np.all(p * A[k] + (1 - p) * A[l] > A[2])


def test_matches_nashpy():
    eqs = list(nash.Game(A, B).support_enumeration())
    assert len(eqs) == 3
    pure = sorted((int(np.argmax(s1)), int(np.argmax(s2)))
                  for s1, s2 in eqs if max(s1) > 0.999 and max(s2) > 0.999)
    assert pure == pure_nash(A, B)
