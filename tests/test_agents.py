import pytest

from agents.beliefs import BeliefRobot, br_to_belief, choose_best_response, expected_payoff
from agents.base import Agent
from agents.policies import (
    AlwaysGo,
    AlwaysYield,
    FCFSRobot,
    MixedNE,
    create_agent,
)
from game.payoffs import A, B, PAYOFFS
from agents.learning import BeliefLearner


def test_expected_payoff_uses_belief_over_opponent_actions() -> None:
    assert expected_payoff(A, "G", (0.2, 0.8, 0.0)) == pytest.approx(2.0)


def test_shared_payoff_matrices_match_all_nine_game_outcomes() -> None:
    assert PAYOFFS == {
        ("G", "G"): (-10.0, -10.0),
        ("G", "Y"): (5.0, 0.0),
        ("G", "S"): (3.0, -1.0),
        ("Y", "G"): (0.0, 5.0),
        ("Y", "Y"): (1.0, 1.0),
        ("Y", "S"): (1.0, 0.0),
        ("S", "G"): (-1.0, 3.0),
        ("S", "Y"): (0.0, 1.0),
        ("S", "S"): (0.0, 0.0),
    }
    assert A.shape == B.shape == (3, 3)


def test_best_response_keeps_all_ties_and_resolves_yield_first() -> None:
    best = br_to_belief(A, (2 / 7, 5 / 7, 0.0))

    assert best == {"G", "Y"}
    assert choose_best_response(best) == "Y"
    assert BeliefRobot((2 / 7, 5 / 7, 0.0)).act({}) == "Y"


@pytest.mark.parametrize("belief", [(0.2, 0.2, 0.2), (-0.1, 1.1, 0.0), (1.0, 0.0)])
def test_belief_robot_rejects_invalid_distributions(belief) -> None:
    with pytest.raises(ValueError):
        BeliefRobot(belief)


def test_learner_uses_starting_counts_and_updates_its_opponent_model() -> None:
    learner = BeliefLearner(initial_counts=(1, 3))

    assert learner.act({"opp_id": 7}) == "G"
    learner.update("G", "G", -10)
    assert learner.counts[7] == [2, 3, 0]
    assert learner.act({"opp_id": 7}) == "Y"


def test_learner_keeps_counts_separate_for_each_opponent() -> None:
    learner = BeliefLearner(initial_counts=(1, 1))
    learner.act({"opp_id": 7})
    learner.update("G", "S", 0)

    assert learner.counts == {7: [1, 1, 1]}
    learner.act({"opp_id": 8})
    assert learner.counts[8] == [1, 1, 0]


@pytest.mark.parametrize("counts", [(0, 0), (-1, 2), (1, 2, 3, 4)])
def test_learner_rejects_invalid_starting_counts(counts) -> None:
    with pytest.raises(ValueError):
        BeliefLearner(initial_counts=counts)


def test_fixed_policies_choose_their_named_action() -> None:
    assert AlwaysGo().act({}) == "G"
    assert AlwaysYield().act({}) == "Y"


def test_mixed_ne_is_repeatable_and_uses_only_go_and_yield() -> None:
    first = MixedNE(seed=13, robot_id=4)
    second = MixedNE(seed=13, robot_id=4)

    first_actions = [first.act({}) for _ in range(1000)]
    second_actions = [second.act({}) for _ in range(1000)]

    assert first_actions == second_actions
    assert set(first_actions) == {"G", "Y"}
    assert sum(action == "G" for action in first_actions) / len(first_actions) == pytest.approx(
        2 / 7, abs=0.05
    )


def test_fcfs_uses_arrival_order_then_robot_id() -> None:
    robot = FCFSRobot(robot_id=2)

    assert robot.act({"arrived_first": True, "opp_id": 7}) == "G"
    assert robot.act({"arrived_first": False, "opp_id": 7, "opp_action": "G"}) == "Y"
    assert robot.act({"arrived_first": False, "opp_id": 7, "opp_action": "Y"}) == "G"
    assert robot.act({"arrived_first": None, "opp_id": 7}) == "G"
    assert FCFSRobot(robot_id=7).act({"arrived_first": None, "opp_id": 2}) == "Y"


def test_fcfs_follower_goes_when_first_robot_yields() -> None:
    follower = FCFSRobot(robot_id=7)
    assert follower.act({"arrived_first": False, "opp_id": 2, "opp_action": "Y"}) == "G"


def test_fcfs_follower_yields_when_first_robot_goes() -> None:
    follower = FCFSRobot(robot_id=7)
    assert follower.act({"arrived_first": False, "opp_id": 2, "opp_action": "G"}) == "Y"


@pytest.mark.parametrize(
    "policy",
    ["AlwaysGo", "AlwaysYield", "MixedNE", "BeliefRobot", "BeliefLearner", "FCFSRobot"],
)
def test_factory_creates_all_six_policies(policy) -> None:
    agent = create_agent(policy, robot_id=2, seed=5)

    assert isinstance(agent, Agent)


def test_factory_maps_experiment_options_to_agent_settings() -> None:
    belief = create_agent("BeliefRobot", robot_id=1, seed=3, greedy_share=0.5)
    learner = create_agent("BeliefLearner", robot_id=1, seed=3, initial_counts=(1, 3))

    assert isinstance(belief, BeliefRobot)
    assert belief.theta == pytest.approx((0.5, 0.5, 0.0))
    assert isinstance(learner, BeliefLearner)
    assert learner.initial_counts == [1, 3, 0]


def test_factory_rejects_unknown_policy() -> None:
    with pytest.raises(ValueError, match="unknown policy"):
        create_agent("Unknown", robot_id=1)

