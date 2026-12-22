"""Simulate one aisle and a small number of robot arrivals."""

from collections import deque
from dataclasses import dataclass
from pathlib import Path
import random
import sys
from typing import Any

from agents.base import ACTIONS, Agent
from game.payoffs import PAYOFFS


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


OPEN_TICK = 15
ACTION_NAMES = {None: "no move", "G": "Go", "Y": "Yield", "S": "Slow creep"}


@dataclass(frozen=True)
class EncounterResult:
    blue_id: int
    orange_id: int
    blue_observation: dict[str, Any]
    orange_observation: dict[str, Any]
    blue_action: str
    orange_action: str
    blue_payoff: float
    orange_payoff: float
    collision: bool


@dataclass(frozen=True)
class RobotRequest:
    robot_id: int
    arrival_tick: int
    agent: Agent


@dataclass
class AisleRunResult:
    encounters: list[EncounterResult]
    completed_ids: list[int]
    collision_ids: list[int]
    finished_tick: int


@dataclass
class WarehouseConfig:
    fleet_size: int = 20
    aisle_count: int = 4
    arrival_probability: float = 0.2
    ticks: int = 5000

    def __post_init__(self) -> None:
        if self.fleet_size < 1 or self.aisle_count < 1 or self.ticks < 1:
            raise ValueError("fleet size, aisle count, and tick count must be positive")
        if not 0 <= self.arrival_probability <= 1:
            raise ValueError("arrival_probability must be between 0 and 1")


@dataclass
class _Aisle:
    west: deque[RobotRequest]
    east: deque[RobotRequest]
    busy_until: int = 0


def _observation(tick: int, arrived_first: bool | None, opp_action: str | None,
                 opp_id: int) -> dict[str, Any]:
    """Build the observation in the contract agreed with Member 3."""
    return {
        "t": tick,
        "arrived_first": arrived_first,
        "opp_action": opp_action,
        "opp_id": opp_id,
    }


def resolve_encounter(
    blue: Agent,
    orange: Agent,
    blue_id: int,
    orange_id: int,
    blue_arrival: int,
    orange_arrival: int,
    tick: int,
) -> EncounterResult:
    """Ask the agents, apply the payoff table, and return one round."""
    blue_first = blue_arrival < orange_arrival
    orange_first = orange_arrival < blue_arrival
    blue_obs = _observation(tick, True if blue_first else False if orange_first else None,
                            None, orange_id)
    orange_obs = _observation(tick, True if orange_first else False if blue_first else None,
                              None, blue_id)

    if blue_first:
        blue_action = blue.act(blue_obs)
        orange_obs["opp_action"] = blue_action
        orange_action = orange.act(orange_obs)
    elif orange_first:
        orange_action = orange.act(orange_obs)
        blue_obs["opp_action"] = orange_action
        blue_action = blue.act(blue_obs)
    else:
        # Same-tick arrivals cannot observe each other's action.
        blue_action = blue.act(blue_obs)
        orange_action = orange.act(orange_obs)

    for action in (blue_action, orange_action):
        if action not in ACTIONS:
            raise ValueError(f"Agent returned invalid action {action!r}. Use G, Y, or S.")

    blue_payoff, orange_payoff = PAYOFFS[blue_action, orange_action]
    blue.update(blue_action, orange_action, blue_payoff)
    orange.update(orange_action, blue_action, orange_payoff)

    return EncounterResult(
        blue_id=blue_id,
        orange_id=orange_id,
        blue_observation=blue_obs.copy(),
        orange_observation=orange_obs.copy(),
        blue_action=blue_action,
        orange_action=orange_action,
        blue_payoff=blue_payoff,
        orange_payoff=orange_payoff,
        collision=blue_action == orange_action == "G",
    )


class DemoAgent:
    """Simple example agent used to run the script directly."""

    name = "DemoAgent"

    def __init__(self, robot_id: int):
        self.robot_id = robot_id

    def act(self, obs: dict[str, Any]) -> str:
        # Yield after observing Go. Go when there is no visible Go action.
        return "Y" if obs["opp_action"] == "G" else "G"

    def update(self, my_action: str, opp_action: str, payoff: float) -> None:
        pass


class WarehouseSimulation:
    """Run a small warehouse with queues at both ends of every aisle."""

    def __init__(self, config: WarehouseConfig | None = None, seed: int = 0,
                 agents: dict[int, Agent] | None = None):
        self.config = config or WarehouseConfig()
        self.random = random.Random(seed)
        self.seed = seed
        self.agents = agents or {
            robot_id: DemoAgent(robot_id) for robot_id in range(self.config.fleet_size)
        }
        if len(self.agents) < self.config.fleet_size:
            raise ValueError("Provide one agent for each robot in the fleet.")
        self.free_ids = deque(range(self.config.fleet_size))
        self.aisles = [
            _Aisle(west=deque(), east=deque())
            for _ in range(self.config.aisle_count)
        ]
        self.returning: dict[int, list[int]] = {}
        self.rows: list[dict[str, Any]] = []
        self.tasks_completed = 0
        self._rounds: dict[tuple[int, int], int] = {}
        self._tick_events: list[str] = []

    def _release_robots(self, tick: int) -> None:
        for robot_id in self.returning.pop(tick, []):
            self.free_ids.append(robot_id)

    def _schedule_return(self, robot_id: int, tick: int, duration: int) -> None:
        self.returning.setdefault(tick + duration, []).append(robot_id)

    def _generate_arrivals(self, tick: int) -> None:
        for aisle_index, aisle in enumerate(self.aisles):
            for side, queue in (("west", aisle.west), ("east", aisle.east)):
                if self.free_ids and self.random.random() < self.config.arrival_probability:
                    robot_id = self.free_ids.popleft()
                    queue.append(RobotRequest(robot_id, tick, self.agents[robot_id]))
                    self._tick_events.append(
                        f"Robot {robot_id} arrives at aisle {aisle_index} ({side})."
                    )

    @staticmethod
    def _policy_name(agent: Agent) -> str:
        return str(getattr(agent, "name", agent.__class__.__name__))

    def _process_aisle(self, aisle_index: int, tick: int) -> None:
        aisle = self.aisles[aisle_index]
        if tick < aisle.busy_until:
            return
        if aisle.west and aisle.east:
            west, east = aisle.west[0], aisle.east[0]
            key = (west.robot_id, east.robot_id)
            round_number = self._rounds.get(key, 0) + 1
            result = resolve_encounter(
                west.agent, east.agent, west.robot_id, east.robot_id,
                west.arrival_tick, east.arrival_tick, tick,
            )
            self.rows.append({
                "exp": "simulation", "seed": self.seed, "tick": tick,
                "aisle": aisle_index, "id1": west.robot_id, "id2": east.robot_id,
                "policy1": self._policy_name(west.agent),
                "policy2": self._policy_name(east.agent),
                "a1": result.blue_action, "a2": result.orange_action,
                "u1": result.blue_payoff, "u2": result.orange_payoff,
                "wait1": tick - west.arrival_tick,
                "wait2": tick - east.arrival_tick,
                "collision": result.collision,
                "sequential": west.arrival_tick != east.arrival_tick,
                "rounds": round_number,
            })
            self._tick_events.append(
                f"Aisle {aisle_index}: robot {west.robot_id} chooses {result.blue_action}, "
                f"robot {east.robot_id} chooses {result.orange_action}; "
                f"scores are {result.blue_payoff}, {result.orange_payoff}."
            )
            if result.blue_action == "Y" and result.orange_action == "Y":
                self._rounds[key] = round_number
                self._tick_events.append(
                    f"Aisle {aisle_index}: both yield; they try again next tick."
                )
                return
            if result.blue_action == "S" and result.orange_action == "S":
                self._rounds[key] = round_number
                self._tick_events.append(
                    f"Aisle {aisle_index}: both slow; they try again next tick."
                )
                return

            self._rounds.pop(key, None)
            if result.collision:
                aisle.west.popleft()
                aisle.east.popleft()
                aisle.busy_until = tick + 5
                self._schedule_return(west.robot_id, tick, 5)
                self._schedule_return(east.robot_id, tick, 5)
                self._tick_events.append(
                    f"Aisle {aisle_index}: collision; both leave and are blocked for 5 ticks."
                )
                return

            if result.blue_action == "G":
                aisle.west.popleft()
                self.tasks_completed += 1
                self._schedule_return(west.robot_id, tick, 3)
                aisle.busy_until = tick + 3
                if result.orange_action == "S":
                    aisle.east.popleft()
                    self._schedule_return(east.robot_id, tick, 1)
                self._tick_events.append(
                    f"Aisle {aisle_index}: robot {west.robot_id} goes; crossing takes 3 ticks."
                )
            elif result.orange_action == "G":
                aisle.east.popleft()
                self.tasks_completed += 1
                self._schedule_return(east.robot_id, tick, 3)
                aisle.busy_until = tick + 3
                if result.blue_action == "S":
                    aisle.west.popleft()
                    self._schedule_return(west.robot_id, tick, 1)
                self._tick_events.append(
                    f"Aisle {aisle_index}: robot {east.robot_id} goes; crossing takes 3 ticks."
                )
            elif result.blue_action == "S":
                aisle.west.popleft()
                self.tasks_completed += 1
                aisle.busy_until = tick + 5
                self._schedule_return(west.robot_id, tick, 5)
                self._tick_events.append(
                    f"Aisle {aisle_index}: slow robot {west.robot_id} crosses in 5 ticks."
                )
            else:
                aisle.east.popleft()
                self.tasks_completed += 1
                aisle.busy_until = tick + 5
                self._schedule_return(east.robot_id, tick, 5)
                self._tick_events.append(
                    f"Aisle {aisle_index}: slow robot {east.robot_id} crosses in 5 ticks."
                )
        elif aisle.west:
            request = aisle.west.popleft()
            self.tasks_completed += 1
            aisle.busy_until = tick + 3
            self._schedule_return(request.robot_id, tick, 3)
            self._tick_events.append(
                f"Aisle {aisle_index}: robot {request.robot_id} crosses alone in 3 ticks."
            )
        elif aisle.east:
            request = aisle.east.popleft()
            self.tasks_completed += 1
            aisle.busy_until = tick + 3
            self._schedule_return(request.robot_id, tick, 3)
            self._tick_events.append(
                f"Aisle {aisle_index}: robot {request.robot_id} crosses alone in 3 ticks."
            )

    def step(self, tick: int) -> list[dict[str, Any]]:
        """Advance the warehouse by one tick and return new conflict rows."""
        self._tick_events = []
        before = len(self.rows)
        self._release_robots(tick)
        self._generate_arrivals(tick)
        for aisle_index in range(len(self.aisles)):
            self._process_aisle(aisle_index, tick)
        return self.rows[before:]

    def run(self, verbose: bool = False) -> list[dict[str, Any]]:
        for tick in range(self.config.ticks):
            self.step(tick)
            if verbose:
                print(f"Tick {tick}")
                for event in self._tick_events:
                    print(f"  {event}")
                for aisle_index, aisle in enumerate(self.aisles):
                    west = [request.robot_id for request in aisle.west]
                    east = [request.robot_id for request in aisle.east]
                    state = f"  Aisle {aisle_index}: west queue {west}, east queue {east}"
                    if tick < aisle.busy_until:
                        state += f", busy until tick {aisle.busy_until}"
                    print(state)
                print(f"  Total crossings completed: {self.tasks_completed}")
        return self.rows


def show_encounter(blue_arrival: int, orange_arrival: int) -> EncounterResult:
    result = resolve_encounter(
        blue=DemoAgent(2),
        orange=DemoAgent(7),
        blue_id=2,
        orange_id=7,
        blue_arrival=blue_arrival,
        orange_arrival=orange_arrival,
        tick=15,
    )
    print(f"Arrivals: Blue at {blue_arrival}, Orange at {orange_arrival}.")
    print(
        f"Blue sees {ACTION_NAMES[result.blue_observation['opp_action']]} "
        f"and chooses {ACTION_NAMES[result.blue_action]}."
    )
    print(
        f"Orange sees {ACTION_NAMES[result.orange_observation['opp_action']]} "
        f"and chooses {ACTION_NAMES[result.orange_action]}."
    )
    print(f"Points (Blue, Orange): ({result.blue_payoff}, {result.orange_payoff})")
    print(f"Collision: {result.collision}")
    return result


def run_one_aisle(blue_arrival: int | None, orange_arrival: int | None) -> None:
    """Queue arrivals until the aisle opens, then show crossing or conflict."""
    arrivals = {"Blue": blue_arrival, "Orange": orange_arrival}
    if blue_arrival is None and orange_arrival is None:
        raise ValueError("At least one robot must arrive.")
    for robot, arrival in arrivals.items():
        if arrival is not None and not 0 <= arrival <= OPEN_TICK:
            raise ValueError(f"{robot}'s arrival must be between tick 0 and {OPEN_TICK}.")

    waiting = [name for name, arrival in arrivals.items()
               if arrival is not None and arrival <= OPEN_TICK]
    print(f"\nTick {OPEN_TICK}: aisle opens. Waiting queue: {', '.join(waiting)}.")
    for name in waiting:
        wait = OPEN_TICK - arrivals[name]
        unit = "tick" if wait == 1 else "ticks"
        print(f"{name} waited {wait} {unit}.")

    if len(waiting) == 1:
        robot = waiting[0]
        print(f"{robot} crosses alone. Aisle reopens at tick {OPEN_TICK + 3}.")
        return

    blue_queue = [] if blue_arrival is None else [RobotRequest(2, blue_arrival, DemoAgent(2))]
    orange_queue = [] if orange_arrival is None else [RobotRequest(7, orange_arrival, DemoAgent(7))]
    result = run_aisle_queues(blue_queue, orange_queue, open_tick=OPEN_TICK)
    if result.encounters:
        for number, encounter in enumerate(result.encounters, start=1):
            print(f"Round {number}: Blue {encounter.blue_action}, Orange {encounter.orange_action}.")
            print(f"Points (Blue, Orange): ({encounter.blue_payoff}, {encounter.orange_payoff}).")
            print(f"Collision: {encounter.collision}")
    if result.collision_ids:
        print(f"Both robots blocked until tick {result.finished_tick}.")
    elif result.completed_ids:
        names = {2: "Blue", 7: "Orange"}
        who = ", ".join(names.get(robot_id, str(robot_id)) for robot_id in result.completed_ids)
        print(f"Crossing completed for {who}. Aisle reopens at tick {result.finished_tick}.")


def run_aisle_queues(
    blue_requests: list[RobotRequest],
    orange_requests: list[RobotRequest],
    open_tick: int = 0,
    max_ticks: int = 100,
) -> AisleRunResult:
    """Process scheduled arrivals, repeat waiting rounds, and advance one aisle."""
    if open_tick < 0 or max_ticks < 1:
        raise ValueError("open_tick must be non-negative and max_ticks must be positive")
    blue_queue = deque(sorted(blue_requests, key=lambda request: request.arrival_tick))
    orange_queue = deque(sorted(orange_requests, key=lambda request: request.arrival_tick))
    all_requests = list(blue_queue) + list(orange_queue)
    if any(request.arrival_tick < 0 for request in all_requests):
        raise ValueError("arrival ticks must be non-negative")
    if len({request.robot_id for request in all_requests}) != len(all_requests):
        raise ValueError("robot IDs must be unique within one aisle run")

    encounters: list[EncounterResult] = []
    completed: list[int] = []
    collisions: list[int] = []
    active_blue: RobotRequest | None = None
    active_orange: RobotRequest | None = None
    busy_until = open_tick

    for tick in range(open_tick, open_tick + max_ticks):
        if active_blue is None and blue_queue and blue_queue[0].arrival_tick <= tick:
            active_blue = blue_queue.popleft()
        if active_orange is None and orange_queue and orange_queue[0].arrival_tick <= tick:
            active_orange = orange_queue.popleft()
        if tick < busy_until:
            continue

        if active_blue is not None and active_orange is not None:
            round_result = resolve_encounter(
                active_blue.agent, active_orange.agent,
                active_blue.robot_id, active_orange.robot_id,
                active_blue.arrival_tick, active_orange.arrival_tick, tick,
            )
            encounters.append(round_result)
            if round_result.collision:
                collisions.extend([active_blue.robot_id, active_orange.robot_id])
                active_blue = active_orange = None
                busy_until = tick + 5
            elif round_result.blue_action == "G":
                completed.append(active_blue.robot_id)
                active_blue = None
                busy_until = tick + 3
                if round_result.orange_action == "S":
                    active_orange = None
            elif round_result.orange_action == "G":
                completed.append(active_orange.robot_id)
                active_orange = None
                busy_until = tick + 3
                if round_result.blue_action == "S":
                    active_blue = None
            elif round_result.blue_action == "S" and round_result.orange_action == "Y":
                completed.append(active_blue.robot_id)
                active_blue = None
                busy_until = tick + 5
            elif round_result.orange_action == "S" and round_result.blue_action == "Y":
                completed.append(active_orange.robot_id)
                active_orange = None
                busy_until = tick + 5
        elif active_blue is not None:
            completed.append(active_blue.robot_id)
            active_blue = None
            busy_until = tick + 3
        elif active_orange is not None:
            completed.append(active_orange.robot_id)
            active_orange = None
            busy_until = tick + 3

        if not blue_queue and not orange_queue and active_blue is None and active_orange is None:
            return AisleRunResult(encounters, completed, collisions, busy_until)

    return AisleRunResult(encounters, completed, collisions, open_tick + max_ticks)


def main() -> None:
    from sim.visual_demo import launch

    launch()


if __name__ == "__main__":
    main()
