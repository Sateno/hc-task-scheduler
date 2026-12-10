"""Build the static CP-SAT assignment and timing model."""

from dataclasses import dataclass

from ortools.sat.python import cp_model

from .models import Scenario


@dataclass
class TaskVariables:
    start: cp_model.IntVar
    end: cp_model.IntVar
    choices: list[tuple[str, cp_model.IntVar]]


@dataclass
class Problem:
    model: cp_model.CpModel
    tasks: dict[str, TaskVariables]
    objective_terms: list[tuple[int, cp_model.IntVar]]


def build_problem(scenario: Scenario) -> Problem:
    model = cp_model.CpModel()
    calendars = {station.id: station.availability for station in scenario.stations}
    station_intervals: dict[str, list[cp_model.IntervalVar]] = {
        station_id: [] for station_id in sorted(calendars)
    }
    tasks: dict[str, TaskVariables] = {}
    objective_terms: list[tuple[int, cp_model.IntVar]] = []

    for task in sorted(scenario.tasks, key=lambda task: task.id):
        start = model.new_int_var(task.release, task.latest_finish, f"start[{task.id}]")
        end = model.new_int_var(task.release, task.latest_finish, f"end[{task.id}]")
        choices = []
        for station_id in sorted(task.eligible_station_ids):
            windows = sorted(calendars[station_id], key=lambda window: window.start)
            for index, window in enumerate(windows):
                lower = max(task.release, window.start)
                upper = min(task.latest_finish, window.end)
                if lower + task.duration > upper:
                    continue
                name = f"{task.id},{station_id},{index}"
                present = model.new_bool_var(f"assigned[{name}]")
                interval = model.new_optional_interval_var(
                    start, task.duration, end, present, f"interval[{name}]"
                )
                model.add(start >= lower).only_enforce_if(present)
                model.add(end <= upper).only_enforce_if(present)
                choices.append((station_id, present))
                station_intervals[station_id].append(interval)
        model.add_exactly_one(present for _, present in choices)
        tasks[task.id] = TaskVariables(start, end, choices)

        upper_tardiness = task.latest_finish - task.soft_due
        if upper_tardiness > 0:
            tardiness = model.new_int_var(0, upper_tardiness, f"tardiness[{task.id}]")
            model.add_max_equality(tardiness, [0, end - task.soft_due])
            objective_terms.append((task.weight, tardiness))

    for intervals in station_intervals.values():
        model.add_no_overlap(intervals)
    for arc in sorted(scenario.precedences, key=lambda arc: (arc.before, arc.after)):
        model.add(tasks[arc.before].end <= tasks[arc.after].start)
    model.minimize(sum(weight * tardiness for weight, tardiness in objective_terms))
    return Problem(model, tasks, objective_terms)
