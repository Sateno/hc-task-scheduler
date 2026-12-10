"""Seeded synthetic instances constructed around a feasible placement."""

from random import Random

from .models import Interval, Precedence, Scenario, Station, Task

SIZES = {"small": (3, 2), "medium": (5, 4)}


def generate(seed: int, size: str) -> Scenario:
    station_count, groups = SIZES[size]
    random = Random(seed)
    station_ids = tuple(f"S{i + 1:02d}" for i in range(station_count))
    patients = tuple(f"P{i + 1:02d}" for i in range(station_count * groups))
    break_start = 10 * (groups // 2)
    break_end = break_start + 2
    horizon = 10 * groups + 2
    stations = tuple(
        Station(station_id, (Interval(0, break_start), Interval(break_end, horizon)))
        if index % 2 == 0 else Station(station_id, (Interval(0, horizon),))
        for index, station_id in enumerate(station_ids)
    )
    tasks = []
    precedences = []
    for group in range(groups):
        batch = patients[group * station_count:(group + 1) * station_count]
        for stage in (1, 2):
            wave_start = 10 * group + 5 * (stage - 1)
            if wave_start >= break_start:
                wave_start += break_end - break_start
            placement = random.sample(station_ids, station_count)
            for patient, station_id in zip(batch, placement):
                task_id = f"{patient}-T{stage}"
                start = wave_start + random.randint(0, 1)
                duration = random.randint(2, 4)
                end = start + duration
                alternatives = [other for other in station_ids if other != station_id]
                eligible = (station_id, random.choice(alternatives))
                tasks.append(Task(
                    id=task_id,
                    patient_id=patient,
                    duration=duration,
                    eligible_station_ids=tuple(sorted(eligible)),
                    release=max(0, start - random.randint(1, 3)),
                    latest_finish=min(horizon, end + random.randint(2, 5)),
                    soft_due=max(0, min(horizon, end + random.randint(-3, 1))),
                    weight=random.randint(1, 5),
                ))
                if stage == 2:
                    precedences.append(Precedence(f"{patient}-T1", task_id))
    return Scenario(horizon, patients, stations, tuple(tasks), tuple(precedences))
