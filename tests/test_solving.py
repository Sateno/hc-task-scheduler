from dataclasses import replace

import pytest
from ortools.sat.python import cp_model

from scheduler.cli import main
from scheduler.models import Assignment, Interval, Schedule, Status
from scheduler.persistence import read_schedule, write_scenario
from scheduler.solving import solve
from scheduler.validation import validate_schedule


def test_proven_weighted_tardiness_optimum(tiny):
    # A then B costs 1 + 3*2 = 7. B then A costs 0 + 3 = 3.
    result = solve(tiny)
    assert result.status is Status.OPTIMAL
    assert result.schedule == Schedule(
        Status.OPTIMAL, 3, (Assignment("A", "S01", 2, 4), Assignment("B", "S01", 0, 2))
    )
    checked = validate_schedule(tiny, result.schedule)
    assert checked.valid
    assert checked.objective == 3


def test_solves_with_precedence_and_calendar(feasible):
    scenario, _ = feasible
    result = solve(scenario)
    assert result.status is Status.OPTIMAL
    assert validate_schedule(scenario, result.schedule).valid


def test_infeasible_has_no_schedule(tiny, tmp_path, capsys):
    station = replace(tiny.stations[0], availability=(Interval(0, 3),))
    scenario = replace(tiny, stations=(station,))
    result = solve(scenario)
    assert result.status is Status.INFEASIBLE
    assert result.schedule is None
    source, output = tmp_path / "scenario.json", tmp_path / "schedule.json"
    write_scenario(source, scenario)
    assert main(["solve", str(source), "--output", str(output)]) == 3
    assert capsys.readouterr().out.strip() == "INFEASIBLE"
    assert not output.exists()


def test_task_cannot_straddle_touching_availability(tiny):
    station = replace(tiny.stations[0], availability=(Interval(0, 1), Interval(1, 2)))
    scenario = replace(tiny, stations=(station,), tasks=tiny.tasks[:1])
    assert solve(scenario).status is Status.INFEASIBLE
    schedule = Schedule(Status.FEASIBLE, 1, (Assignment("A", "S01", 0, 2),))
    assert "violates availability" in validate_schedule(scenario, schedule).errors[0]


def test_feasible_status_writes_incumbent(tiny, monkeypatch, tmp_path, capsys):
    actual_solve = cp_model.CpSolver.solve

    def report_feasible(self, model):
        assert actual_solve(self, model) == cp_model.OPTIMAL
        return cp_model.FEASIBLE

    monkeypatch.setattr(cp_model.CpSolver, "solve", report_feasible)
    source, output = tmp_path / "scenario.json", tmp_path / "schedule.json"
    write_scenario(source, tiny)
    assert main(["solve", str(source), "--output", str(output)]) == 0
    assert capsys.readouterr().out.strip() == "FEASIBLE objective=3"
    schedule = read_schedule(output)
    assert schedule.status is Status.FEASIBLE
    assert validate_schedule(tiny, schedule).valid


def test_unknown_status_leaves_output_untouched(tiny, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cp_model.CpSolver, "solve", lambda self, model: cp_model.UNKNOWN)
    source, output = tmp_path / "scenario.json", tmp_path / "schedule.json"
    write_scenario(source, tiny)
    assert main(["solve", str(source), "--output", str(output)]) == 4
    assert capsys.readouterr().out.strip() == "UNKNOWN"
    assert not output.exists()
    output.write_text("previous result", encoding="utf-8")
    assert main(["solve", str(source), "--output", str(output)]) == 4
    assert output.read_text(encoding="utf-8") == "previous result"


def test_model_invalid_is_an_error(tiny, tmp_path, capsys):
    heavy_task = replace(tiny.tasks[0], weight=2**62)
    source, output = tmp_path / "scenario.json", tmp_path / "schedule.json"
    write_scenario(source, replace(tiny, tasks=(heavy_task, tiny.tasks[1])))
    assert main(["solve", str(source), "--output", str(output)]) == 1
    assert "MODEL_INVALID" in capsys.readouterr().err
    assert not output.exists()


def test_objective_keeps_integer_precision(tiny):
    task = replace(tiny.tasks[0], weight=(2**53) + 1)
    scenario = replace(tiny, tasks=(task,))
    result = solve(scenario)
    assert result.status is Status.OPTIMAL
    assert result.schedule.objective == (2**53) + 1
    assert validate_schedule(scenario, result.schedule).valid
