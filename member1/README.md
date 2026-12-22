# Warehouse Robot Game Theory

A Python project about two autonomous robots sharing a narrow warehouse aisle. The team will use game theory to study safe crossing, waiting and robot decision rules.

## Run the visual dashboard

The local dashboard shows four aisles, robot queues, decisions, payoffs, learning history and collision risk. From the project folder, double-click `warehouse_live/Launch.cmd`, or run:

```powershell
.\.venv\Scripts\python.exe .\warehouse_live\server.py
```

The server opens the dashboard in your browser and stays active in the terminal. Close the dashboard with Ctrl+C in that terminal. Choose the same settings and random seed to replay the same dashboard run. For the original experiment's aisle assignment behavior, open **Advanced** and select **Original experiment** under Traffic routing.

## Run the experiments

```powershell
.\.venv\Scripts\python.exe experiments\run_all.py --seeds 10 --ticks 5000 --outdir results
```

This writes the E1–E5 encounter logs and `results/delivery_summary.csv`.

## Project folders

- `game/` — shared payoff table and game calculations
- `agents/` — robot decision rules
- `sim/` — warehouse simulation
- `experiments/` — repeatable experiment runs
- `tests/` — checks for project behavior
- `results/` — generated simulation data and figures
- `report/` — final report materials

## Repository history

- `chore: add project structure` — establish the project folders and initial README.
- `feat: complete warehouse agents and experiments` — add the six policies, four-aisle simulation, tests and E1–E5 data.
- `fix: support direct warehouse launch` — fix imports when the simulator starts as a script.
- The current commit adds the local visual dashboard and its launch guide.

## Static analysis and performance analysis

```
pip install -r requirements.txt
python experiments/run_all.py --seeds 10
python -m game.normal_form
python -m analysis.analyze
python -m pytest
```

`game.normal_form` writes the dominance, IESDS and Nash results and the payoff heatmap. `analysis.analyze` reads the logs and writes the E1–E5 summaries, figures and `results/theory_vs_sim.csv`.
