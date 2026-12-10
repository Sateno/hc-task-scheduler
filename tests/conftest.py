import pytest

from scheduler.models import Assignment, Interval, Precedence, Scenario, Schedule, Station, Status, Task


@pytest.fixture
def feasible():
    scenario = Scenario(
        horizon=12,
        patients=("P01",),
        stations=(
            Station("S01", (Interval(0, 6), Interval(7, 12))),
            Station("S02", (Interval(0, 12),)),
        ),
        tasks=(
            Task("A", "P01", 2, ("S01",), 1, 9, 2, 3),
            Task("B", "P01", 2, ("S01",), 0, 9, 4, 2),
            Task("C", "P01", 2, ("S02",), 0, 12, 12, 1),
        ),
        precedences=(Precedence("A", "B"),),
    )
    schedule = Schedule(
        Status.FEASIBLE, 5,
        (Assignment("A", "S01", 1, 3), Assignment("B", "S01", 3, 5), Assignment("C", "S02", 1, 3)),
    )
    return scenario, schedule


@pytest.fixture
def tiny():
    return Scenario(
        4, ("P01", "P02"), (Station("S01", (Interval(0, 4),)),),
        (Task("A", "P01", 2, ("S01",), 0, 4, 1, 1),
         Task("B", "P02", 2, ("S01",), 0, 4, 2, 3)),
        (),
    )
