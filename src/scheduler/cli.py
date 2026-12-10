"""Command-line entry point for the baseline workflow."""

import argparse
import sys
from pathlib import Path

from .generation import SIZES, generate
from .models import InputError, Status
from .persistence import read_scenario, read_schedule, write_scenario, write_schedule
from .validation import validate_schedule


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Static scheduling for synthetic treatment tasks")
    commands = parser.add_subparsers(dest="command", required=True)
    generate_parser = commands.add_parser("generate", help="write a seeded synthetic scenario")
    generate_parser.add_argument("--seed", type=int, required=True)
    generate_parser.add_argument("--size", choices=SIZES, required=True)
    generate_parser.add_argument("--output", type=Path, required=True)
    solve_parser = commands.add_parser("solve", help="solve a scenario")
    solve_parser.add_argument("scenario", type=Path)
    solve_parser.add_argument("--output", type=Path, required=True)
    solve_parser.add_argument("--time-limit", type=float, help="positive number of seconds (default: 30)")
    commands.add_parser("validate", help="independently check a schedule")
    plot_parser = commands.add_parser("plot", help="validate a schedule and render a PNG")
    for command in (commands.choices["validate"], plot_parser):
        command.add_argument("scenario", type=Path)
        command.add_argument("schedule", type=Path)
    plot_parser.add_argument("--output", type=Path, required=True)
    return parser


def _protect_inputs(output: Path, *inputs: Path) -> None:
    for path in inputs:
        if output.resolve() == path.resolve() or (output.exists() and output.samefile(path)):
            raise InputError(f"output path must differ from input {path}")


def _solve(args: argparse.Namespace) -> int:
    from .solving import DEFAULT_TIME_LIMIT, solve

    scenario = read_scenario(args.scenario)
    _protect_inputs(args.output, args.scenario)
    time_limit = DEFAULT_TIME_LIMIT if args.time_limit is None else args.time_limit
    result = solve(scenario, time_limit=time_limit)
    if result.schedule is not None:
        write_schedule(args.output, result.schedule)
        print(f"{result.status.value} objective={result.schedule.objective}")
        return 0
    print(result.status.value)
    return 3 if result.status == Status.INFEASIBLE else 4


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "generate":
            write_scenario(args.output, generate(args.seed, args.size))
            return 0
        if args.command == "solve":
            return _solve(args)
        scenario = read_scenario(args.scenario)
        schedule = read_schedule(args.schedule)
        result = validate_schedule(scenario, schedule)
        if not result.valid:
            for error in result.errors:
                print(f"Invalid schedule: {error}", file=sys.stderr)
            return 5
        if args.command == "validate":
            print(f"VALID objective={result.objective}")
        else:
            from .visualization import plot_gantt

            _protect_inputs(args.output, args.scenario, args.schedule)
            plot_gantt(scenario, schedule, args.output)
        return 0
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
