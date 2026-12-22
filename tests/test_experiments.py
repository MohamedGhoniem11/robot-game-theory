import csv

import pytest

from agents.policies import create_agent
from experiments.run_all import _experiment_cases, CSV_COLUMNS, SUMMARY_COLUMNS, run_and_write_experiments


def test_experiment_runner_writes_encounters_and_delivery_summary(tmp_path) -> None:
    run_and_write_experiments(seeds=1, ticks=10, output=tmp_path, agent_factory=create_agent)

    encounter_files = sorted(tmp_path.glob("encounters_E*.csv"))
    assert [path.name for path in encounter_files] == [
        "encounters_E1.csv",
        "encounters_E2.csv",
        "encounters_E3.csv",
        "encounters_E4.csv",
        "encounters_E5.csv",
    ]
    for path in encounter_files:
        with path.open(newline="", encoding="utf-8") as file:
            reader = csv.DictReader(file)
            assert reader.fieldnames == list(CSV_COLUMNS)
            rows = list(reader)
        if path.name == "encounters_E5.csv":
            assert all(row["sequential"] == "False" for row in rows)

    with (tmp_path / "delivery_summary.csv").open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        assert reader.fieldnames == list(SUMMARY_COLUMNS)
        summaries = list(reader)
    assert len(summaries) == 40
    assert all(int(row["tasks_completed"]) >= 0 for row in summaries)
    assert sum(row["exp"] == "E5_MixedNE" for row in summaries) == 1


@pytest.mark.parametrize("seeds,ticks", [(0, 1), (-1, 2), (1, 0)])
def test_experiment_runner_rejects_non_positive_run_sizes(tmp_path, seeds, ticks) -> None:
    with pytest.raises(ValueError, match="positive"):
        run_and_write_experiments(seeds, ticks, tmp_path, create_agent)


def test_e4_different_condition_assigns_opposite_priors_within_fleet() -> None:
    cases = {name: selector for name, _seed, selector, _config in _experiment_cases(1, 1)}
    different = cases["E4_different"]
    first_policy, first_options = different(0)
    second_policy, second_options = different(19)

    assert first_policy == second_policy == "BeliefLearner"
    assert first_options["initial_counts"] == (1, 3)
    assert second_options["initial_counts"] == (3, 1)
