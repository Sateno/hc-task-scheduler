"""Run CP-SAT and extract independently checked results."""

from math import isfinite

from ortools.sat.python import cp_model

from .constraints import Problem, build_problem
from .models import Assignment, Scenario, Schedule, SolveResult, Status
from .validation import validate_schedule

DEFAULT_TIME_LIMIT = 30.0


class SolverError(ValueError):
    """The solver could not operate on the supplied model."""


def _extract_result(solver: cp_model.CpSolver, status: int, problem: Problem) -> SolveResult:
    if status == cp_model.MODEL_INVALID:
        raise SolverError(f"MODEL_INVALID: {problem.model.validate() or solver.response_stats()}")
    if status == cp_model.INFEASIBLE:
        return SolveResult(Status.INFEASIBLE)
    if status == cp_model.UNKNOWN:
        return SolveResult(Status.UNKNOWN)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise SolverError(f"unrecognized CP-SAT status {status}")

    result_status = Status.OPTIMAL if status == cp_model.OPTIMAL else Status.FEASIBLE
    assignments = []
    for task_id, variables in problem.tasks.items():
        selected = [
            station_id for station_id, present in variables.choices if solver.boolean_value(present)
        ]
        if len(selected) != 1:
            raise SolverError(f"solver returned {len(selected)} assignments for task {task_id!r}")
        assignments.append(Assignment(
            task_id, selected[0], solver.value(variables.start), solver.value(variables.end)
        ))
    objective = sum(weight * solver.value(variable) for weight, variable in problem.objective_terms)
    schedule = Schedule(result_status, objective, tuple(assignments))
    return SolveResult(result_status, schedule)


def solve(scenario: Scenario, *, time_limit: float = DEFAULT_TIME_LIMIT) -> SolveResult:
    if not isfinite(time_limit) or time_limit <= 0:
        raise SolverError("time limit must be a finite positive number of seconds")
    try:
        problem = build_problem(scenario)
    except (OverflowError, TypeError, ValueError) as error:
        raise SolverError(f"MODEL_INVALID: could not encode the CP-SAT model ({error})") from error

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit
    solver.parameters.num_search_workers = 1
    solver.parameters.random_seed = 0
    result = _extract_result(solver, solver.solve(problem.model), problem)
    if result.schedule is not None:
        validation = validate_schedule(scenario, result.schedule)
        if not validation.valid:
            raise SolverError("solver result failed validation: " + "; ".join(validation.errors))
    return result
