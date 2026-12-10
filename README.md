# hc-task-scheduler

Assign all required synthetic treatment tasks to capacity-one stations in a fixed horizon. The scheduler uses OR-Tools CP-SAT to minimize priority-weighted tardiness. A separate validator checks the assignment, timing, and objective directly against the scenario JSON. All example data use synthetic IDs.

## Install and run

Use Python 3.10 or newer. The tests and CLI commands below are the same in Windows Git Bash and Linux Bash.

### Windows with Git Bash

Open **Git Bash** and go to the checkout. If this is a fresh checkout, run `python -m venv .venv` first from the repository root using a Windows Python installation on PATH.

```bash
cd /c/rl_projects/src/repos/hc-task-scheduler
source .venv/Scripts/activate
```

### Linux

From the repository root, create and activate a virtual environment. On Debian or Ubuntu, the `python3-venv` package provides virtual environment support if your system Python lacks it.

```bash
python3 -m venv .venv
source .venv/bin/activate
```

When moving the repository between Windows and Linux, transfer the source and any scenario or schedule JSON you want to keep. Create a new virtual environment on each OS.

### Install, test, and run the demo

From the repository root with the virtual environment active, run these commands.

```bash
python -m pip install -e ".[dev]"
python -m pytest -q
scheduler generate --seed 42 --size small --output scenario.json
scheduler solve scenario.json --output schedule.json
scheduler validate scenario.json schedule.json
scheduler plot scenario.json schedule.json --output gantt.png
```

The solver defaults to a 30-second limit. Use `--time-limit SECONDS` on `solve` to change it. One search worker, a fixed solver seed, and stable IDs make runs easier to reproduce. Results may vary with solver versions, platforms, and time limits. The Gantt is a headless PNG with one lane per station, a patient color legend, and time in slots. Darker lane bands mark gaps in station availability.

The included [small scenario](examples/small.json) has 6 patients and 12 tasks, and the [medium scenario](examples/medium.json) has 20 patients and 40 tasks. Both use seed 42. Generate either size by passing its name to `--size`. The generator constructs feasible instances from an internal placement and writes only the scenario.

## Scenario and schedule JSON

| Field | Meaning |
| --- | --- |
| `horizon` | Positive integer number of time slots. |
| `patients` | Array of unique synthetic patient ID strings. |
| `stations` | Records with a unique string `id` and `availability`, an array of `[start, end]` pairs. |
| `tasks` | Records with unique string `id`, `patient_id`, `duration`, `eligible_station_ids`, `release`, `latest_finish`, `soft_due`, and `weight`. |
| `precedences` | Records with `before` and `after` task IDs, forming a directed acyclic graph. |

Times are integers. Each station availability interval is half-open within the horizon. Availability intervals on one station must be disjoint and may touch. Each task must fit inside a single listed interval. An empty availability array means the station is closed for the entire horizon. Task hard windows satisfy `0 <= release < latest_finish <= horizon`. Durations and weights are positive integers. Soft due times may lie anywhere from zero through the horizon, including outside a task's hard window. A scenario with a valid hard window too short for its task is well-formed and infeasible. Tasks of the same patient may overlap at different stations when their precedence arcs permit it.

A schedule contains `status`, integer `objective`, and `assignments`. Each assignment contains `task_id`, `station_id`, `start`, and `end`. The validator checks the status field, every task's placement, station conflicts, precedence, and the reported objective. The solver certifies optimality.

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Command succeeded. For `solve`, `OPTIMAL` means proven optimal and `FEASIBLE` means an incumbent was found without proof of optimality. Both write a schedule. |
| 1 | Malformed input, a file error, invalid solver options, or a solver error such as `MODEL_INVALID`. |
| 2 | Command-line usage error. |
| 3 | `INFEASIBLE`. The solver proved there is no schedule. |
| 4 | `UNKNOWN`. The solver stopped without finding a schedule or proving infeasibility. |
| 5 | `validate` or `plot` found violations in a well-formed schedule. |

On codes 3 and 4, `solve` prints the status and leaves the output path untouched. Use the exit code to determine whether a run wrote a new schedule.

See the [mathematical model](docs/mathematical_model.md) for the hard constraints and objective.
