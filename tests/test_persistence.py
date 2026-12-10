import json
from pathlib import Path

import pytest

from scheduler.cli import main
from scheduler.generation import generate
from scheduler.models import InputError
from scheduler.persistence import read_scenario, read_schedule, write_scenario, write_schedule
from scheduler.solving import solve
from scheduler.validation import validate_schedule

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


@pytest.mark.parametrize("size", ["small", "medium"])
def test_same_seed_round_trip_and_committed_example(size, tmp_path):
    scenario = generate(42, size)
    assert generate(42, size) == scenario
    assert generate(43, size) != scenario
    path = tmp_path / "scenario.json"
    write_scenario(path, scenario)
    assert read_scenario(path) == read_scenario(EXAMPLES / f"{size}.json") == scenario
    result = solve(scenario)
    assert result.schedule is not None
    assert validate_schedule(scenario, result.schedule).valid
    path = tmp_path / "schedule.json"
    write_schedule(path, result.schedule)
    assert read_schedule(path) == result.schedule


@pytest.mark.parametrize(("mutate", "expected"), [
    (lambda data: data.update(horizon=True), "horizon must be an integer"),
    (lambda data: data.pop("tasks"), "missing tasks"),
    (lambda data: data["tasks"][0].update(duration=0), "positive duration and weight"),
    (lambda data: data["tasks"][0].update(patient_id="missing"), "unknown patient"),
    (lambda data: data["tasks"][0].update(eligible_station_ids=[]), "at least one eligible station"),
    (lambda data: data["tasks"][0].update(eligible_station_ids=["missing"]), "unknown station"),
    (lambda data: data["tasks"][0].update(latest_finish=0), "invalid hard window"),
    (lambda data: data["tasks"].append(data["tasks"][0]), "duplicate task ID"),
    (lambda data: data["stations"][0].update(availability=[[6, 4]]), "invalid availability"),
    (lambda data: data["stations"][0].update(availability=[[0, 6], [5, 7]]), "overlapping availability"),
    (lambda data: data["precedences"].append({"before": "A", "after": "other"}), "unknown task"),
    (lambda data: data["precedences"].append({"before": "B", "after": "A"}), "cyclic precedence"),
])
def test_rejects_inconsistent_scenario(feasible, tmp_path, mutate, expected):
    scenario, _ = feasible
    path = tmp_path / "scenario.json"
    write_scenario(path, scenario)
    data = json.loads(path.read_text(encoding="utf-8"))
    mutate(data)
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(InputError, match=expected):
        read_scenario(path)


@pytest.mark.parametrize(("content", "expected"), [
    ("{", "Expecting property name"),
    ('{"horizon": 12, "horizon": 5}', "duplicate JSON key"),
    ('{"horizon": NaN}', "invalid JSON constant"),
])
def test_rejects_malformed_json(content, expected, tmp_path, capsys):
    source, output = tmp_path / "scenario.json", tmp_path / "schedule.json"
    source.write_text(content, encoding="utf-8")
    assert main(["solve", str(source), "--output", str(output)]) == 1
    assert expected in capsys.readouterr().err
    assert not output.exists()


def test_schedule_rejects_no_solution_status(tmp_path):
    path = tmp_path / "schedule.json"
    path.write_text('{"status":"UNKNOWN","objective":0,"assignments":[]}', encoding="utf-8")
    with pytest.raises(InputError, match="schedule status"):
        read_schedule(path)
