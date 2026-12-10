"""Render a station-lane Gantt as a PNG using a headless canvas."""

from pathlib import Path

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.colors import hsv_to_rgb
from matplotlib.figure import Figure
from matplotlib.patches import Patch
from matplotlib.ticker import MaxNLocator

from .models import Scenario, Schedule


def plot_gantt(scenario: Scenario, schedule: Schedule, path: Path) -> None:
    stations = sorted(scenario.stations, key=lambda station: station.id)
    lane = {station.id: index for index, station in enumerate(stations)}
    patient_by_task = {task.id: task.patient_id for task in scenario.tasks}
    patients = sorted({patient_by_task[item.task_id] for item in schedule.assignments})
    colors = {
        patient: hsv_to_rgb(((index * 0.618034) % 1, 0.58, 0.85))
        for index, patient in enumerate(patients)
    }
    legend_columns = min(8, len(patients)) or 1
    legend_rows = (len(patients) + legend_columns - 1) // legend_columns
    figure = Figure(figsize=(11, max(3, 1.5 + len(stations) * 0.46 + legend_rows * 0.32)))
    canvas = FigureCanvasAgg(figure)
    grid = figure.add_gridspec(
        2, 1, height_ratios=[max(2, len(stations) * 0.45), max(0.28, legend_rows * 0.32)]
    )
    axes = figure.add_subplot(grid[0])
    legend_axes = figure.add_subplot(grid[1])
    legend_axes.set_axis_off()
    if patients:
        legend_axes.legend(
            handles=[Patch(facecolor=colors[patient], label=patient) for patient in patients],
            title="Patient", ncol=legend_columns, loc="center", frameon=False, fontsize=8,
        )

    for station in stations:
        index = lane[station.id]
        axes.barh(index, scenario.horizon, height=0.72, color="#e1e5eb", linewidth=0)
        for window in station.availability:
            axes.barh(
                index, window.end - window.start, left=window.start, height=0.72,
                color="#f6f7f9", linewidth=0,
            )
    for item in schedule.assignments:
        index = lane[item.station_id]
        patient = patient_by_task[item.task_id]
        axes.barh(
            index, item.end - item.start, left=item.start, height=0.56,
            color=colors[patient], edgecolor="#314158", linewidth=0.55,
        )

    axes.set(
        title="Treatment schedule", xlabel="Time (slots)", ylabel="Station",
        xlim=(0, scenario.horizon), ylim=(max(1, len(stations)) - 0.5, -0.5),
        yticks=range(len(stations)), yticklabels=[station.id for station in stations],
    )
    axes.xaxis.set_major_locator(MaxNLocator(integer=True))
    axes.set_axisbelow(True)
    axes.grid(axis="x", color="#d3dbe5", linewidth=0.7)
    figure.tight_layout()
    canvas.print_png(path)
