from sim.warehouse import (
    RobotRequest,
    WarehouseConfig,
    WarehouseSimulation,
    resolve_encounter,
    run_aisle_queues,
    run_one_aisle,
)


class FixedAgent:
    """A small test agent that returns one chosen action."""

    name = "FixedAgent"

    def __init__(self, action: str):
        self.action = action
        self.observations: list[dict] = []
        self.updates: list[tuple[str, str, float]] = []

    def act(self, obs: dict) -> str:
        self.observations.append(obs.copy())
        return self.action

    def update(self, my_action: str, opp_action: str, payoff: float) -> None:
        self.updates.append((my_action, opp_action, payoff))


class SequenceAgent(FixedAgent):
    def __init__(self, actions: list[str]):
        super().__init__(actions[0])
        self.actions = actions

    def act(self, obs: dict) -> str:
        self.observations.append(obs.copy())
        action = self.actions.pop(0)
        return action


def test_simultaneous_robots_cannot_see_each_other_move() -> None:
    blue, orange = FixedAgent("G"), FixedAgent("Y")

    result = resolve_encounter(blue, orange, 2, 7, 12, 12, 15)

    assert blue.observations[0]["opp_action"] is None
    assert orange.observations[0]["opp_action"] is None
    assert result.blue_payoff == 5
    assert result.orange_payoff == 0


def test_later_robot_sees_earlier_robot_action() -> None:
    blue, orange = FixedAgent("G"), FixedAgent("Y")

    result = resolve_encounter(blue, orange, 2, 7, 12, 14, 15)

    assert blue.observations[0]["arrived_first"] is True
    assert blue.observations[0]["opp_action"] is None
    assert orange.observations[0]["arrived_first"] is False
    assert orange.observations[0]["opp_action"] == "G"
    assert not result.collision


def test_both_go_is_logged_as_collision_in_result() -> None:
    blue, orange = FixedAgent("G"), FixedAgent("G")

    result = resolve_encounter(blue, orange, 2, 7, 12, 12, 15)

    assert result.collision is True
    assert (result.blue_payoff, result.orange_payoff) == (-10, -10)
    assert blue.updates == [("G", "G", -10)]
    assert orange.updates == [("G", "G", -10)]


def test_lone_robot_crosses_without_conflict(capsys) -> None:
    run_one_aisle(blue_arrival=12, orange_arrival=None)

    output = capsys.readouterr().out
    assert "Blue crosses alone" in output
    assert "Collision" not in output


def test_both_yield_repeat_then_one_robot_crosses() -> None:
    blue = SequenceAgent(["Y", "G"])
    orange = SequenceAgent(["Y", "Y"])
    blue_request = RobotRequest(2, 0, blue)
    orange_request = RobotRequest(7, 0, orange)

    result = run_aisle_queues([blue_request], [orange_request], open_tick=0)

    assert [(r.blue_action, r.orange_action) for r in result.encounters] == [
        ("Y", "Y"), ("G", "Y")
    ]
    assert result.completed_ids == [2, 7]
    assert result.collision_ids == []


def test_slow_creep_crosses_in_five_ticks_while_other_robot_waits() -> None:
    slow = FixedAgent("S")
    yielding = FixedAgent("Y")
    slow_request = RobotRequest(2, 0, slow)
    yielding_request = RobotRequest(7, 0, yielding)

    result = run_aisle_queues([slow_request], [yielding_request], open_tick=0)

    assert len(result.encounters) == 1
    encounter = result.encounters[0]
    assert (encounter.blue_action, encounter.orange_action) == ("S", "Y")
    assert (encounter.blue_payoff, encounter.orange_payoff) == (0, 1)
    assert result.completed_ids == [2, 7]
    assert result.collision_ids == []
    assert result.finished_tick == 8


def test_collision_blocks_both_robots_for_five_ticks() -> None:
    blue_request = RobotRequest(2, 0, FixedAgent("G"))
    orange_request = RobotRequest(7, 0, FixedAgent("G"))

    result = run_aisle_queues([blue_request], [orange_request], open_tick=0)

    assert len(result.encounters) == 1
    encounter = result.encounters[0]
    assert encounter.collision is True
    assert (encounter.blue_payoff, encounter.orange_payoff) == (-10, -10)
    assert result.completed_ids == []
    assert result.collision_ids == [2, 7]
    assert result.finished_tick == 5


def test_round_number_resets_when_a_new_robot_pair_meets() -> None:
    blue = SequenceAgent(["Y", "G"])
    orange = SequenceAgent(["Y", "Y", "G"])
    next_west = FixedAgent("G")
    unused = FixedAgent("Y")
    agents = {1: next_west, 2: blue, 3: unused, 7: orange}
    simulation = WarehouseSimulation(
        WarehouseConfig(fleet_size=4, aisle_count=1, arrival_probability=0, ticks=8),
        agents=agents,
    )
    simulation.aisles[0].west.extend([
        RobotRequest(2, 0, blue),
        RobotRequest(1, 0, next_west),
    ])
    simulation.aisles[0].east.extend([
        RobotRequest(7, 0, orange),
        RobotRequest(3, 0, unused),
    ])

    rows = simulation.run()

    assert [(row["id1"], row["id2"], row["rounds"]) for row in rows] == [
        (2, 7, 1), (2, 7, 2), (1, 7, 1)
    ]


def test_seeded_warehouse_run_uses_multiple_aisles() -> None:
    config = WarehouseConfig(fleet_size=8, aisle_count=2, arrival_probability=0.25, ticks=25)

    first = WarehouseSimulation(config, seed=7)
    second = WarehouseSimulation(config, seed=7)
    first_rows = first.run()
    second_rows = second.run()

    assert len(first.aisles) == 2
    assert first_rows == second_rows
    assert all(0 <= row["aisle"] < 2 for row in first_rows)
