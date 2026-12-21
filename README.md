# Warehouse Robot Game Theory

A Python project about two autonomous robots sharing a narrow warehouse aisle. The team will use game theory to study safe crossing, waiting and robot decision rules.

## Project folders

- `game/` — shared payoff table and game calculations
- `agents/` — robot decision rules
- `sim/` — warehouse simulation
- `experiments/` — repeatable experiment runs
- `tests/` — checks for project behavior
- `results/` — generated simulation data and figures
- `report/` — final report materials

## Planned commit sequence

1. `chore: add project structure` — create the folders and this README.
2. `feat: add shared game model` — add the agreed actions and payoffs.
3. `feat: add robot policies` — add fixed and learning agents.
4. `feat: add warehouse simulator` — add aisle queues and conflict outcomes.
5. `feat: add experiment runner` — run E1–E5 and save results.
6. `test: verify game and simulation` — add checks for theory and simulator behavior.

This first push contains the README and empty folder markers only. Lecture PDFs, other Markdown notes, images and Python source files are not part of this commit.
