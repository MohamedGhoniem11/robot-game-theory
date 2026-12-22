from warehouse_live.replay import build
from sim.warehouse import WarehouseConfig, WarehouseSimulation
from agents.policies import create_agent


def test_crossing_clock():
    frames = build(first="FCFSRobot", mix=100, traffic=100, ticks=4)
    assert [f["finished"] for f in frames] == [0, 0, 0, 4]
    assert build(first="AlwaysGo", mix=100, traffic=100, ticks=10)[-1]["finished"] == 0


def test_engine_agreement():
    frames = build(first="MixedNE", mix=100, ticks=100, balanced=0)
    rows = WarehouseSimulation(WarehouseConfig(20, 4, .35, 100), 7,
                               {i: create_agent("MixedNE", i, 7) for i in range(20)}).run()
    assert [(e["tick"], e["lane"], *(a["action"] for a in e["pair"]))
            for f in frames for e in f["events"]] == [
        (r["tick"], r["aisle"], r["a1"], r["a2"]) for r in rows]


def test_balanced_dispatch():
    frames = build(first="FCFSRobot", mix=100, traffic=100, ticks=100)
    for f in frames:
        ids = [r for lines in f["queues"] for line in lines for r in line]
        ids.extend(r for m in f["moves"] if m for r in m["ids"])
        assert len(ids) == len(set(ids)) <= 20
        loads = [sum(map(len, lines)) + int(bool(m))
                 for lines, m in zip(f["queues"], f["moves"])]
        assert max(loads) - min(loads) <= 1
