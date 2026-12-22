"""Run the five warehouse experiments and write encounter and delivery CSVs."""

from __future__ import annotations

import argparse
import csv
from contextlib import ExitStack
from pathlib import Path
import sys
from typing import Any, Callable, Iterator

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sim.warehouse import WarehouseConfig, WarehouseSimulation


CSV_COLUMNS = (
    "exp", "seed", "tick", "aisle", "id1", "id2", "policy1", "policy2",
    "a1", "a2", "u1", "u2", "wait1", "wait2", "collision", "sequential", "rounds",
)
SUMMARY_COLUMNS = (
    "exp", "seed", "policies", "fleet_size", "aisle_count", "arrival_probability",
    "ticks", "tasks_completed", "encounter_rounds", "simultaneous_rounds", "collisions",
)
AgentFactory = Callable[..., Any]
PolicySelector = Callable[[int], tuple[str, dict[str, Any]]]


def _experiment_cases(seeds: int, ticks: int) -> Iterator[tuple[str, int, PolicySelector, WarehouseConfig]]:
    if seeds < 1 or ticks < 1:
        raise ValueError("seeds and ticks must be positive")

    def config(load: float = 0.2) -> WarehouseConfig:
        return WarehouseConfig(fleet_size=20, aisle_count=4, arrival_probability=load, ticks=ticks)

    policies = ("AlwaysGo", "AlwaysYield", "MixedNE", "BeliefRobot", "BeliefLearner", "FCFSRobot")
    for policy in policies:
        for seed in range(seeds):
            yield f"E1_{policy}", seed, lambda _robot, p=policy: (p, {}), config()

    for load in (0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50):
        for policy in ("FCFSRobot", "MixedNE"):
            for seed in range(seeds):
                yield (
                    f"E2_{policy}_{load:.2f}", seed,
                    lambda _robot, p=policy: (p, {}), config(load),
                )

    for share in (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0):
        for seed in range(seeds):
            yield (
                f"E3_greedy_{share:.1f}", seed,
                lambda robot, p=share: (
                    ("AlwaysGo", {}) if robot < round(20 * p)
                    else ("BeliefRobot", {"greedy_share": p})
                ), config(),
            )

    for label, counts in (("same", (1, 1)), ("different", (1, 3))):
        for seed in range(seeds):
            yield (
                f"E4_{label}", seed,
                lambda robot, label=label, c=counts: (
                    "BeliefLearner",
                    {"initial_counts": ((1, 3) if robot < 10 else (3, 1))}
                    if label == "different" else {"initial_counts": c},
                ), config(),
            )

    for seed in range(seeds):
        yield "E5_MixedNE", seed, lambda _robot: ("MixedNE", {}), config()


def _run_case(
    name: str,
    seed: int,
    policy_for_id: PolicySelector,
    agent_factory: AgentFactory,
    config: WarehouseConfig,
) -> tuple[list[dict[str, Any]], WarehouseSimulation, dict[int, Any]]:
    agents = {
        robot_id: agent_factory(policy, robot_id, seed, **options)
        for robot_id in range(config.fleet_size)
        for policy, options in (policy_for_id(robot_id),)
    }
    simulation = WarehouseSimulation(config, seed=seed, agents=agents)
    rows = simulation.run()
    for row in rows:
        row["exp"] = name
    return rows, simulation, agents


def run_case(
    name: str,
    seed: int,
    policy_for_id: PolicySelector,
    agent_factory: AgentFactory,
    config: WarehouseConfig,
) -> list[dict[str, Any]]:
    """Run one configuration and return its encounter rows."""
    rows, _simulation, _agents = _run_case(name, seed, policy_for_id, agent_factory, config)
    return rows


def run_experiments(seeds: int, ticks: int, agent_factory: AgentFactory) -> dict[str, list[dict[str, Any]]]:
    """Collect all encounter rows in memory; useful for short checks."""
    results = {f"E{number}": [] for number in range(1, 6)}
    for name, seed, selector, config in _experiment_cases(seeds, ticks):
        rows = run_case(name, seed, selector, agent_factory, config)
        experiment = name[:2]
        if experiment == "E5":
            rows = [row for row in rows if not row["sequential"]]
        results[experiment].extend(rows)
    return results


def write_results(results: dict[str, list[dict[str, Any]]], output: Path) -> None:
    """Write collected encounter rows using the agreed shared header."""
    output.mkdir(parents=True, exist_ok=True)
    for name, rows in results.items():
        with (output / f"encounters_{name}.csv").open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=CSV_COLUMNS)
            writer.writeheader()
            writer.writerows(rows)


def run_and_write_experiments(
    seeds: int,
    ticks: int,
    output: Path,
    agent_factory: AgentFactory,
) -> None:
    """Write each run as it completes to keep memory use bounded."""
    output.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        encounter_writers = {}
        for number in range(1, 6):
            name = f"E{number}"
            file = stack.enter_context(
                (output / f"encounters_{name}.csv").open("w", newline="", encoding="utf-8")
            )
            writer = csv.DictWriter(file, fieldnames=CSV_COLUMNS)
            writer.writeheader()
            encounter_writers[name] = writer

        summary_file = stack.enter_context(
            (output / "delivery_summary.csv").open("w", newline="", encoding="utf-8")
        )
        summary_writer = csv.DictWriter(summary_file, fieldnames=SUMMARY_COLUMNS)
        summary_writer.writeheader()

        for name, seed, selector, config in _experiment_cases(seeds, ticks):
            rows, simulation, agents = _run_case(name, seed, selector, agent_factory, config)
            eligible_rows = [row for row in rows if name[:2] != "E5" or not row["sequential"]]
            experiment = name[:2]
            encounter_writers[experiment].writerows(eligible_rows)
            policy_names = sorted({str(getattr(agent, "name", agent.__class__.__name__))
                                   for agent in agents.values()})
            summary_writer.writerow({
                "exp": name,
                "seed": seed,
                "policies": "+".join(policy_names),
                "fleet_size": config.fleet_size,
                "aisle_count": config.aisle_count,
                "arrival_probability": config.arrival_probability,
                "ticks": config.ticks,
                "tasks_completed": simulation.tasks_completed,
                "encounter_rounds": len(eligible_rows),
                "simultaneous_rounds": sum(not row["sequential"] for row in eligible_rows),
                "collisions": sum(row["collision"] for row in eligible_rows),
            })


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=10)
    parser.add_argument("--ticks", type=int, default=5000)
    parser.add_argument("--outdir", type=Path, default=Path("results"))
    args = parser.parse_args()
    try:
        from agents.policies import create_agent
    except ImportError as error:
        raise SystemExit("Could not load the robot policies from agents.policies.") from error
    run_and_write_experiments(args.seeds, args.ticks, args.outdir, create_agent)
    print(f"Wrote E1-E5 encounter logs and delivery_summary.csv to {args.outdir}.")


if __name__ == "__main__":
    main()
