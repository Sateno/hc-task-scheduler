"""Strict JSON readers and human-readable writers."""

import json
from dataclasses import asdict
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from .models import Assignment, InputError, Interval, Precedence, Scenario, Schedule, Station, Status, Task


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise InputError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise InputError(f"invalid JSON constant {value!r}")


def _read(path: Path) -> Any:
    try:
        return json.loads(
            path.read_text(encoding="utf-8-sig"),
            object_pairs_hook=_unique_object,
            parse_constant=_reject_constant,
        )
    except (ValueError, RecursionError) as error:
        raise InputError(str(error)) from error


def _write(path: Path, value: Any) -> None:
    temporary = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=path.parent, delete=False
        ) as handle:
            temporary = Path(handle.name)
            json.dump(value, handle, indent=2)
            handle.write("\n")
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _record(value: Any, fields: dict[str, type], label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise InputError(f"{label} must be an object")
    missing = fields.keys() - value.keys()
    extra = value.keys() - fields.keys()
    if missing or extra:
        details = []
        if missing:
            details.append(f"missing {', '.join(sorted(missing))}")
        if extra:
            details.append(f"unexpected {', '.join(sorted(extra))}")
        raise InputError(f"{label}: {', '.join(details)}")
    for key, expected in fields.items():
        if type(value[key]) is not expected:
            json_type = {int: "an integer", str: "a string", list: "an array"}[expected]
            raise InputError(f"{label}.{key} must be {json_type}")
    return value


def _strings(value: list[Any], label: str) -> tuple[str, ...]:
    if any(not isinstance(item, str) for item in value):
        raise InputError(f"{label} must be an array of strings")
    return tuple(value)


def _interval(value: Any, label: str) -> Interval:
    if not isinstance(value, list) or len(value) != 2 or any(type(slot) is not int for slot in value):
        raise InputError(f"{label} must be an array of two integers")
    return Interval(*value)


def _station(value: Any, label: str) -> Station:
    record = _record(value, {"id": str, "availability": list}, label)
    availability = tuple(
        _interval(item, f"{label}.availability[{index}]")
        for index, item in enumerate(record["availability"])
    )
    return Station(record["id"], availability)


def _task(value: Any, label: str) -> Task:
    record = _record(value, {
        "id": str, "patient_id": str, "duration": int, "eligible_station_ids": list,
        "release": int, "latest_finish": int, "soft_due": int, "weight": int,
    }, label)
    eligible = _strings(record["eligible_station_ids"], f"{label}.eligible_station_ids")
    return Task(**{**record, "eligible_station_ids": eligible})


def read_scenario(path: Path) -> Scenario:
    try:
        record = _record(_read(path), {
            "horizon": int, "patients": list, "stations": list, "tasks": list, "precedences": list,
        }, "scenario")
        return Scenario(
            horizon=record["horizon"],
            patients=_strings(record["patients"], "patients"),
            stations=tuple(_station(item, f"stations[{i}]") for i, item in enumerate(record["stations"])),
            tasks=tuple(_task(item, f"tasks[{i}]") for i, item in enumerate(record["tasks"])),
            precedences=tuple(
                Precedence(**_record(item, {"before": str, "after": str}, f"precedences[{i}]"))
                for i, item in enumerate(record["precedences"])
            ),
        )
    except InputError as error:
        raise InputError(f"{path}: {error}") from error


def write_scenario(path: Path, scenario: Scenario) -> None:
    data = asdict(scenario)
    data["stations"] = [
        {"id": station.id, "availability": [[window.start, window.end] for window in station.availability]}
        for station in scenario.stations
    ]
    _write(path, data)


def read_schedule(path: Path) -> Schedule:
    try:
        record = _record(_read(path), {"status": str, "objective": int, "assignments": list}, "schedule")
        if record["status"] not in (Status.OPTIMAL.value, Status.FEASIBLE.value):
            raise InputError("schedule status must be OPTIMAL or FEASIBLE")
        if record["objective"] < 0:
            raise InputError("schedule objective must be nonnegative")
        assignments = tuple(
            Assignment(**_record(item, {
                "task_id": str, "station_id": str, "start": int, "end": int,
            }, f"assignments[{i}]"))
            for i, item in enumerate(record["assignments"])
        )
        return Schedule(Status(record["status"]), record["objective"], assignments)
    except InputError as error:
        raise InputError(f"{path}: {error}") from error


def write_schedule(path: Path, schedule: Schedule) -> None:
    _write(path, asdict(schedule))
