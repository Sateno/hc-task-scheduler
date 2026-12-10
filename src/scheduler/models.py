"""Scenario and result records, with scenario consistency checks."""

from dataclasses import dataclass
from enum import Enum
from graphlib import CycleError, TopologicalSorter


class InputError(ValueError):
    """Invalid input data."""


@dataclass(frozen=True)
class Interval:
    start: int
    end: int


@dataclass(frozen=True)
class Station:
    id: str
    availability: tuple[Interval, ...]


@dataclass(frozen=True)
class Task:
    id: str
    patient_id: str
    duration: int
    eligible_station_ids: tuple[str, ...]
    release: int
    latest_finish: int
    soft_due: int
    weight: int


@dataclass(frozen=True)
class Precedence:
    before: str
    after: str


def _unique_ids(ids: tuple[str, ...], label: str) -> set[str]:
    seen: set[str] = set()
    for identifier in ids:
        if not isinstance(identifier, str) or not identifier.strip():
            raise InputError(f"{label} IDs must be nonempty strings")
        if identifier in seen:
            raise InputError(f"duplicate {label} ID {identifier!r}")
        seen.add(identifier)
    return seen


@dataclass(frozen=True)
class Scenario:
    horizon: int
    patients: tuple[str, ...]
    stations: tuple[Station, ...]
    tasks: tuple[Task, ...]
    precedences: tuple[Precedence, ...]

    def __post_init__(self) -> None:
        if type(self.horizon) is not int or self.horizon <= 0:
            raise InputError("horizon must be a positive integer")
        patient_ids = _unique_ids(self.patients, "patient")
        station_ids = _unique_ids(tuple(station.id for station in self.stations), "station")
        task_ids = _unique_ids(tuple(task.id for task in self.tasks), "task")

        for station in self.stations:
            for interval in station.availability:
                if any(type(slot) is not int for slot in (interval.start, interval.end)) or not (
                    0 <= interval.start < interval.end <= self.horizon
                ):
                    raise InputError(f"station {station.id!r} has invalid availability {interval}")
            previous_end = 0
            for interval in sorted(station.availability, key=lambda interval: interval.start):
                if interval.start < previous_end:
                    raise InputError(f"station {station.id!r} has overlapping availability")
                previous_end = interval.end

        for task in self.tasks:
            label = f"task {task.id!r}"
            if task.patient_id not in patient_ids:
                raise InputError(f"{label} references unknown patient {task.patient_id!r}")
            if any(type(value) is not int for value in (
                task.duration, task.weight, task.release, task.latest_finish, task.soft_due
            )):
                raise InputError(f"{label} requires integer duration, weight and times")
            if task.duration <= 0 or task.weight <= 0:
                raise InputError(f"{label} requires positive duration and weight")
            if not 0 <= task.release < task.latest_finish <= self.horizon:
                raise InputError(f"{label} has an invalid hard window")
            if not 0 <= task.soft_due <= self.horizon:
                raise InputError(f"{label} soft due time must be in [0, horizon]")
            if not task.eligible_station_ids:
                raise InputError(f"{label} requires at least one eligible station")
            for station_id in _unique_ids(task.eligible_station_ids, f"{label} eligible station"):
                if station_id not in station_ids:
                    raise InputError(f"{label} references unknown station {station_id!r}")

        graph: TopologicalSorter[str] = TopologicalSorter()
        seen: set[Precedence] = set()
        for arc in self.precedences:
            if arc.before not in task_ids or arc.after not in task_ids:
                raise InputError(f"precedence {arc.before!r} -> {arc.after!r} references an unknown task")
            if arc in seen:
                raise InputError(f"duplicate precedence {arc.before!r} -> {arc.after!r}")
            seen.add(arc)
            graph.add(arc.after, arc.before)
        try:
            graph.prepare()
        except CycleError as error:
            raise InputError(f"cyclic precedence: {' -> '.join(error.args[1])}") from error


class Status(str, Enum):
    OPTIMAL = "OPTIMAL"
    FEASIBLE = "FEASIBLE"
    INFEASIBLE = "INFEASIBLE"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class Assignment:
    task_id: str
    station_id: str
    start: int
    end: int


@dataclass(frozen=True)
class Schedule:
    status: Status
    objective: int
    assignments: tuple[Assignment, ...]


@dataclass(frozen=True)
class SolveResult:
    status: Status
    schedule: Schedule | None = None
