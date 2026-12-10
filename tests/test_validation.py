from dataclasses import replace

import pytest

from scheduler.models import Assignment
from scheduler.validation import validate_schedule


def test_accepts_back_to_back_and_concurrent_tasks_of_one_patient(feasible):
    scenario, schedule = feasible
    result = validate_schedule(scenario, schedule)
    assert result.errors == ()
    assert result.objective == 5


@pytest.mark.parametrize(("index", "replacement", "expected"), [
    (0, None, "missing task"),
    (0, Assignment("B", "S01", 1, 3), "duplicate task"),
    (0, Assignment("extra", "S01", 1, 3), "unknown task"),
    (0, Assignment("A", "S01", 1, 4), "incorrect duration"),
    (0, Assignment("A", "S02", 1, 3), "ineligible station"),
    (0, Assignment("A", "unknown", 1, 3), "unknown station"),
    (0, Assignment("A", "S01", 0, 2), "hard window"),
    (0, Assignment("A", "S01", 8, 10), "hard window"),
    (0, Assignment("A", "S01", 5, 7), "availability"),
    (1, Assignment("B", "S01", 2, 4), "overlap"),
    (0, Assignment("A", "S01", 7, 9), "precedence"),
])
def test_rejects_invalid_assignments(feasible, index, replacement, expected):
    scenario, schedule = feasible
    assignments = list(schedule.assignments)
    if replacement is None:
        assignments.pop(index)
    else:
        assignments[index] = replacement
    result = validate_schedule(scenario, replace(schedule, assignments=tuple(assignments)))
    assert not result.valid
    assert any(expected in message for message in result.errors)


def test_rejects_incorrect_objective(feasible):
    scenario, schedule = feasible
    result = validate_schedule(scenario, replace(schedule, objective=4))
    assert result.objective == 5
    assert result.errors == ("objective mismatch: reported 4, recomputed 5",)
