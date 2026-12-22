from warehouse_live.replay import build
from game.payoffs import PAYOFFS
import pytest


def test_slow_trial_and_scores():
    assert build(ticks=10) == build(ticks=10, slow=0)
    frames = build(slow=40, traffic=100, ticks=100)
    scores = [0] * 20
    seen = set()
    for frame in frames:
        for e in frame["events"]:
            a, b = e["pair"]
            key = a["action"], b["action"]
            seen.add(key)
            assert PAYOFFS[key] == (a["payoff"], b["payoff"])
            for r in (a, b):
                assert sum(r["sigma"]) == pytest.approx(1)
                assert r["sigma"][2] == .4
                scores[r["id"]] += r["payoff"]
            if set(key) == {"S", "Y"}:
                assert frame["moves"][e["lane"]]["end"] == e["tick"] + 5
        assert frame["totals"] == scores
    assert seen == set(PAYOFFS)
    assert all(PAYOFFS["Y", a][0] == PAYOFFS["S", a][0]+1 for a in "GYS")
    always = build(first="AlwaysGo", mix=100, slow=40, traffic=100, ticks=2)
    assert always[0]["events"][0]["risk"] == pytest.approx(.36)
    slow = build(first="BeliefLearner", mix=100, slow=100, traffic=100, ticks=2)
    assert slow[1]["events"][0]["pair"][0]["after"] == [1, 1, 2]


def test_risk():
    for policy, chance in [("MixedNE", (2/7)**2), ("FCFSRobot", 0),
                           ("AlwaysGo", 1), ("AlwaysYield", 0), ("Custom", .77**2)]:
        frames = build(first=policy, mix=100, go=77, traffic=100, ticks=25)
        events = [e for f in frames for e in f["events"]]
        assert events and all(e["risk"] == chance for e in events)
        for e in events:
            a, b = e["pair"]
            assert (a["payoff"], b["payoff"]) == PAYOFFS[a["action"], b["action"]]


def test_learning_and_replay():
    frames = build(traffic=100, mix=100, ticks=20, prior_g=2, prior_y=5)
    a = frames[0]["events"][0]["pair"][0]
    assert a["before"] == [2, 5, 0] and a["after"] == [2, 6, 0]
    assert a["action"] == "Y"
    assert abs(a["scores"][0] - a["scores"][1]) < 1e-9
    assert build(ticks=30) == build(ticks=30)
