"""Capture each aisle before and after the warehouse resolves its queue heads."""

import random

from agents.policies import MixedNE, create_agent
from game.payoffs import ACTIONS, PAYOFFS
from agents.learning import BeliefLearner
from sim.warehouse import RobotRequest, WarehouseConfig, WarehouseSimulation
from warehouse_live.metrics import decision


class Custom(MixedNE):
    name = "Custom"

    def act(self, obs):
        return "G" if self.rng.random() < self.chance else "Y"


class DemoPolicy:
    """Add an independent Slow trial while preserving the policy's feedback."""

    def __init__(self, base, slow, rng):
        self.base = base
        self.name = base.name
        self.slow = slow
        self.rng = rng

    def act(self, obs):
        self.intended = self.base.act(obs)
        return "S" if self.rng.random() < self.slow else self.intended

    def update(self, my_action, opp_action, payoff):
        self.base.update(my_action, opp_action, payoff)


class Replay(WarehouseSimulation):
    balanced = True
    cursor = 0

    def _generate_arrivals(self, tick):
        if not self.balanced:
            return super()._generate_arrivals(tick)
        # Sample all entrances before allocating scarce robots. Break load ties
        # by rotating the first aisle after each assignment.
        requests = [(i, side) for i in range(len(self.aisles)) for side in range(2)
                    if self.random.random() < self.config.arrival_probability]

        def priority(request):
            i, side = request
            aisle = self.aisles[i]
            active = len(self.motion[i]["ids"]) if self.motion[i] else 0
            queue = (aisle.west, aisle.east)[side]
            return (len(aisle.west) + len(aisle.east) + active,
                    (i - self.cursor) % len(self.aisles), len(queue), side != tick % 2)

        while requests and self.free_ids:
            i, side = min(requests, key=priority)
            requests.remove((i, side))
            aisle = self.aisles[i]
            robot = self.free_ids.popleft()
            queue = (aisle.west, aisle.east)[side]
            queue.append(RobotRequest(robot, tick, self.agents[robot]))
            self.cursor = (i + 1) % len(self.aisles)

    def _process_aisle(self, aisle_index, tick):
        aisle = self.aisles[aisle_index]
        if tick < aisle.busy_until or not (aisle.west or aisle.east):
            return
        heads = [q[0] for q in (aisle.west, aisle.east) if q]
        ids = [h.robot_id for h in heads]
        priors = [
            h.agent.base.counts.get(ids[1-i], h.agent.base.initial_counts).copy()
            if len(heads) == 2 and isinstance(h.agent.base, BeliefLearner) else None
            for i, h in enumerate(heads)
        ]
        side = 0 if aisle.west else 1
        super()._process_aisle(aisle_index, tick)
        crash = False
        if len(heads) == 2:
            row = self.rows[-1]
            pair = [dict(id=h.robot_id, arrival=h.arrival_tick,
                         **decision(h.agent, ids[1-i], row[f"a{i+1}"], row[f"u{i+1}"], priors[i]))
                    for i, h in enumerate(heads)]
            risk = pair[0]["p"] * pair[1]["p"]
            crash = row["collision"]
            self.events.append(dict(lane=aisle_index, tick=tick, pair=pair, risk=risk,
                                    crash=crash, round=row["rounds"]))
            if aisle.busy_until <= tick:
                return
            side = int(row["a2"] == "G" or (row["a2"], row["a1"]) == ("S", "Y"))
        self.motion[aisle_index] = dict(start=tick, end=aisle.busy_until, crash=crash,
                                        ids=ids if crash else [ids[-1 if side else 0]], side=side)


def build(fleet=20, traffic=35, seed=7, first="BeliefLearner", second="MixedNE",
          mix=50, go=50, belief=20, prior_g=1, prior_y=1, ticks=300, balanced=1, slow=0):
    for value, low, high in [(fleet, 2, 48), (seed, 0, 99999), (ticks, 1, 1000),
                             (prior_g, 1, 20), (prior_y, 1, 20), (balanced, 0, 1),
                             *((v, 0, 100) for v in (traffic, mix, go, belief, slow))]:
        if type(value) is not int or not low <= value <= high:
            raise ValueError("Setting outside allowed range")
    order = list(range(fleet))
    random.Random(seed).shuffle(order)
    group = set(order[:round(fleet * mix / 100)])
    agents = {}
    for i in range(fleet):
        policy = first if i in group else second
        if policy == "Custom":
            agents[i] = Custom(seed, i)
            agents[i].chance = go / 100
        else:
            options = {"BeliefRobot": {"greedy_share": belief / 100},
                       "BeliefLearner": {"initial_counts": (prior_g, prior_y)}}
            agents[i] = create_agent(policy, i, seed, **options.get(policy, {}))
        agents[i] = DemoPolicy(agents[i], slow / 100, random.Random(f"slow:{seed}:{i}"))
    sim = Replay(WarehouseConfig(fleet, 4, traffic / 100, ticks), seed, agents)
    sim.balanced = bool(balanced)
    sim.motion = [None] * 4
    frames = []
    finished = crashes = rounds = expected = 0
    totals = [0] * fleet
    for t in range(ticks):
        for i, move in enumerate(sim.motion):
            if move and move["end"] == t:
                finished += int(not move["crash"])
                sim.motion[i] = None
        sim.events = []
        sim.step(t)
        for event in sim.events:
            for player in event["pair"]:
                totals[player["id"]] += player["payoff"]
        rounds += len(sim.events)
        crashes += sum(e["crash"] for e in sim.events)
        expected += sum(e["risk"] for e in sim.events)
        queues = [[[r.robot_id for r in q] for q in (a.west, a.east)] for a in sim.aisles]
        frames.append(dict(queues=queues, moves=sim.motion.copy(), events=sim.events, totals=totals.copy(),
                           finished=finished, rounds=rounds, crashes=crashes, expected=expected))
    frames[0]["policies"] = [agent.name for agent in agents.values()]
    frames[0]["matrix"] = [[PAYOFFS[a, b] for b in ACTIONS] for a in ACTIONS]
    return frames

