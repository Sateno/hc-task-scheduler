"""Check assignments and objective using only scenario and schedule records."""

from collections import Counter, defaultdict
from dataclasses import dataclass

from .models import Assignment, Scenario, Schedule, Status


@dataclass(frozen=True)
class ValidationResult:
    errors: tuple[str, ...]
    objective: int | None

    @property
    def valid(self) -> bool:
        return not self.errors


def validate_schedule(scenario: Scenario, schedule: Schedule) -> ValidationResult:
    tasks = {task.id: task for task in scenario.tasks}
    stations = {station.id: station for station in scenario.stations}
    counts = Counter(item.task_id for item in schedule.assignments)
    errors: list[str] = []
    if schedule.status not in (Status.OPTIMAL, Status.FEASIBLE):
        errors.append("schedule status must be OPTIMAL or FEASIBLE")
    if type(schedule.objective) is not int or schedule.objective < 0:
        errors.append("schedule objective must be a nonnegative integer")
    for task_id in sorted(tasks.keys() - counts.keys()):
        errors.append(f"missing task {task_id!r}")
    for task_id, count in sorted(counts.items()):
        if count > 1:
            errors.append(f"duplicate task {task_id!r}")

    by_task: dict[str, Assignment] = {}
    by_station: dict[str, list[Assignment]] = defaultdict(list)
    for item in schedule.assignments:
        task = tasks.get(item.task_id)
        station = stations.get(item.station_id)
        label = f"task {item.task_id!r}"
        if task is None:
            errors.append(f"unknown task {item.task_id!r}")
        if station is None:
            errors.append(f"{label} uses unknown station {item.station_id!r}")
        if task is not None and item.station_id not in task.eligible_station_ids:
            errors.append(f"{label} uses ineligible station {item.station_id!r}")
        if type(item.start) is not int or type(item.end) is not int:
            errors.append(f"{label} requires integer start and end")
            continue
        if not 0 <= item.start < item.end <= scenario.horizon:
            errors.append(f"{label} must have positive length within the horizon")
        if task is not None:
            if item.end - item.start != task.duration:
                errors.append(f"{label} has incorrect duration")
            if item.start < task.release or item.end > task.latest_finish:
                errors.append(f"{label} violates its hard window")
            by_task[item.task_id] = item
        if station is not None:
            if not any(window.start <= item.start < item.end <= window.end
                       for window in station.availability):
                errors.append(f"{label} violates availability of station {station.id!r}")
            by_station[station.id].append(item)

    for station_id, items in sorted(by_station.items()):
        ordered = sorted(items, key=lambda item: (item.start, item.end, item.task_id))
        previous = ordered[0]
        for item in ordered[1:]:
            if previous.end > item.start:
                errors.append(
                    f"station {station_id!r} has overlap between "
                    f"{previous.task_id!r} and {item.task_id!r}"
                )
            if item.end > previous.end:
                previous = item

    for arc in scenario.precedences:
        before = by_task.get(arc.before)
        after = by_task.get(arc.after)
        if before is not None and after is not None and before.end > after.start:
            errors.append(f"precedence {arc.before!r} -> {arc.after!r} is violated")

    if counts.keys() != tasks.keys() or any(count != 1 for count in counts.values()):
        return ValidationResult(tuple(errors), None)
    if by_task.keys() != tasks.keys():
        return ValidationResult(tuple(errors), None)
    objective = sum(
        task.weight * max(0, by_task[task.id].end - task.soft_due)
        for task in tasks.values()
    )
    if schedule.objective != objective:
        errors.append(f"objective mismatch: reported {schedule.objective}, recomputed {objective}")
    return ValidationResult(tuple(errors), objective)
