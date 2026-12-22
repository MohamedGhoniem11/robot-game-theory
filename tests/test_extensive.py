# Checks the game trees, the matrices and their pure equilibria
from game.extensive import full_tree, induced_normal_form, pure_nash, reduce_full_tree, tree
from game.mixed import A2, B2
from game.payoffs import A, B


def named_ne(perfect_info):
    MA, MB, rows, cols = induced_normal_form(tree, perfect_info)
    return [(rows[i], cols[j]) for i, j in pure_nash(MA, MB)]


def test_strategy_spaces():
    assert induced_normal_form(tree)[2:] == (["G", "Y"], ["GG", "GY", "YG", "YY"])
    assert induced_normal_form(tree, False)[2:] == (["G", "Y"], ["G", "Y"])


def test_induced_matrix():
    MA, MB, _, _ = induced_normal_form(tree)
    assert MA.tolist() == [[-10, -10, 5, 5], [0, 1, 0, 1]]
    assert MB.tolist() == [[-10, -10, 0, 0], [5, 1, 5, 1]]


def test_pure_ne_when_b_sees():
    assert named_ne(True) == [("G", "YG"), ("G", "YY"), ("Y", "GG")]


def test_unseen_move_gives_the_simultaneous_game():
    MA, MB, _, _ = induced_normal_form(tree, False)
    assert (MA == A2).all() and (MB == B2).all()
    assert named_ne(False) == [("G", "Y"), ("Y", "G")]


def weakly_dominates(x, y):
    return (x >= y).all() and (x > y).any()


def test_full_tree_sizes():
    assert [step[0].shape for step in reduce_full_tree()] == [(3, 27), (3, 8), (2, 4)]


def test_full_tree_unseen_is_the_3x3_game():
    MA, MB, _, _ = induced_normal_form(full_tree, False)
    assert (MA == A).all() and (MB == B).all()


def test_plans_with_slow_are_weakly_dominated():
    _, MB, _, plans = reduce_full_tree()[0]
    for j, plan in enumerate(plans):
        if "S" in plan:
            assert weakly_dominates(MB[:, plans.index(plan.replace("S", "Y"))], MB[:, j])


def test_row_slow_is_weakly_dominated():
    MA = reduce_full_tree()[1][0]
    assert weakly_dominates(MA[1], MA[2]) and not (MA[1] > MA[2]).all()


def test_dropped_third_letter_never_matters():
    MA, MB, _, plans = reduce_full_tree()[1]
    for j in range(0, len(plans), 2):
        assert plans[j][:2] == plans[j + 1][:2]
        assert (MA[:2, j] == MA[:2, j + 1]).all() and (MB[:2, j] == MB[:2, j + 1]).all()


def test_reduction_ends_at_the_2x4_game():
    MA, MB, rows, cols = reduce_full_tree()[2]
    MA2, MB2, rows2, cols2 = induced_normal_form(tree)
    assert (MA == MA2).all() and (MB == MB2).all() and (rows, cols) == (rows2, cols2)


def test_slow_never_changes_what_the_robots_do():
    counts = []
    for MA, MB, rows, plans in reduce_full_tree():
        cells = pure_nash(MA, MB)
        counts.append(len(cells))
        assert {(rows[i], plans[j][i]) for i, j in cells} == {("G", "Y"), ("Y", "G")}
    assert counts == [12, 6, 3]
