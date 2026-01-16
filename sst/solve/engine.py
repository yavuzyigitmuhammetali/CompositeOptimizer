from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from ortools.sat.python import cp_model

from sst.model.types import ANGLE_STRINGS, SSTSolution
from sst.solve.problem import SSTProblem
from sst.solve.validation import InputValidator


@dataclass
class SolutionRecord:
    objective_value: Optional[int]
    grid: List[List[str]]
    status: str
    attempt: int
    seed: int
    time_s: float
    stage: str


@dataclass
class AttemptReport:
    attempt: int
    seed: int
    status: str
    runtime_s: float
    objective_value: Optional[int]
    stage_reports: List[Dict[str, object]] = field(default_factory=list)
    notes: Dict[str, str] = field(default_factory=dict)


@dataclass
class SolveResult:
    best_solution: Optional[SSTSolution]
    solutions_pool: List[SolutionRecord]
    attempts: List[AttemptReport]
    status: str
    elapsed_s: float
    validation_errors: List[str] = field(default_factory=list)


class StopToken:
    def __init__(self) -> None:
        self._stop_requested = False

    def request_stop(self) -> None:
        self._stop_requested = True

    def stop_requested(self) -> bool:
        return self._stop_requested


class SolutionPool:
    def __init__(self, max_size: int) -> None:
        self._max_size = max_size
        self._solutions: List[SolutionRecord] = []
        self._keys = set()

    def add(self, record: SolutionRecord) -> None:
        key = tuple(tuple(row) for row in record.grid)
        if key in self._keys:
            return
        self._keys.add(key)
        self._solutions.append(record)
        # Keep the pool ordered by objective value, with None treated as worst.
        self._solutions.sort(
            key=lambda rec: rec.objective_value
            if rec.objective_value is not None
            else float("inf")
        )
        if len(self._solutions) > self._max_size:
            removed = self._solutions[self._max_size :]
            self._solutions = self._solutions[: self._max_size]
            for rec in removed:
                self._keys.discard(tuple(tuple(row) for row in rec.grid))

    def top(self, limit: Optional[int] = None) -> List[SolutionRecord]:
        if limit is None:
            return list(self._solutions)
        return list(self._solutions[:limit])

    def __len__(self) -> int:
        return len(self._solutions)


class SolutionCollector(cp_model.CpSolverSolutionCallback):
    def __init__(
        self,
        *,
        vars,
        data,
        objective_terms,
        pool: SolutionPool,
        attempt: int,
        seed: int,
        stage: str,
        start_time: float,
        stop_token: Optional[StopToken],
        on_improvement_only: bool,
        stop_after: Optional[int],
    ) -> None:
        super().__init__()
        self._vars = vars
        self._data = data
        self._pool = pool
        self._attempt = attempt
        self._seed = seed
        self._stage = stage
        self._start_time = start_time
        self._stop_token = stop_token
        self._on_improvement_only = on_improvement_only
        self._stop_after = stop_after
        self._has_objective = bool(objective_terms)
        self._best_obj: Optional[int] = None

    def OnSolutionCallback(self) -> None:
        if self._stop_token and self._stop_token.stop_requested():
            self.StopSearch()
            return
        obj = int(self.ObjectiveValue()) if self._has_objective else 0
        if (
            self._on_improvement_only
            and self._best_obj is not None
            and obj >= self._best_obj
        ):
            return
        self._best_obj = obj
        grid = self._extract_grid()
        self._pool.add(
            SolutionRecord(
                objective_value=obj,
                grid=grid,
                status="FEASIBLE",
                attempt=self._attempt,
                seed=self._seed,
                time_s=time.perf_counter() - self._start_time,
                stage=self._stage,
            )
        )
        if self._stop_after is not None and len(self._pool) >= self._stop_after:
            self.StopSearch()

    def _extract_grid(self) -> List[List[str]]:
        angle = self._vars["angle"]
        active = self._vars["active"]
        R_full = self._data["R_full"]
        row_map = self._data["row_map_full_to_model"]
        P = self._data["P"]
        grid = []
        for r in range(R_full):
            r_model = row_map[r]
            angle_str = ANGLE_STRINGS[int(self.Value(angle[r_model]))]
            row = []
            for p in range(P):
                if self.Value(active[r_model][p]) == 0:
                    row.append("DROP")
                else:
                    row.append(angle_str)
            grid.append(row)
        return grid


def _validation_result(problem: SSTProblem) -> Optional[List[str]]:
    return InputValidator.validate_feasibility(
        T=problem.T,
        locks=problem.locks,
        targets=problem.targets,
        rules=problem.rules,
        counts_semantics=problem.counts_semantics,
    )


def _invalid_result(errors: List[str]) -> SolveResult:
    solution = SSTSolution(
        status="INFEASIBLE",
        objective_value=None,
        grid=[],
        rule_report={},
        notes={"validation_errors": "; ".join(errors)},
        infeasible_assumptions=errors,
    )
    return SolveResult(
        best_solution=solution,
        solutions_pool=[],
        attempts=[],
        status="INFEASIBLE",
        elapsed_s=0.0,
        validation_errors=list(errors),
    )


def _clone_problem(
    problem: SSTProblem,
    *,
    seed: int,
    num_search_workers: int,
    time_limit_s: Optional[float],
) -> SSTProblem:
    return SSTProblem(
        T=problem.T,
        locks=problem.locks,
        targets=problem.targets,
        rules=problem.rules,
        counts_semantics=problem.counts_semantics,
        time_limit_s=time_limit_s,
        num_search_workers=num_search_workers,
        lexicographic_tiers=problem.lexicographic_tiers,
        use_half_laminate=problem.use_half_laminate,
        random_seed=seed,
    )


def _attempt_solve(
    problem: SSTProblem,
    *,
    attempt: int,
    seed: int,
    time_limit_s: Optional[float],
    num_search_workers: int,
    pool: SolutionPool,
    stop_token: Optional[StopToken],
    on_improvement_only: bool,
    stop_after: Optional[int],
) -> Tuple[AttemptReport, SSTSolution]:
    start = time.perf_counter()
    attempt_problem = _clone_problem(
        problem,
        seed=seed,
        num_search_workers=num_search_workers,
        time_limit_s=time_limit_s,
    )

    def callback_factory(vars, data, objective_terms, stage_name):
        return SolutionCollector(
            vars=vars,
            data=data,
            objective_terms=objective_terms,
            pool=pool,
            attempt=attempt,
            seed=seed,
            stage=stage_name,
            start_time=start,
            stop_token=stop_token,
            on_improvement_only=on_improvement_only,
            stop_after=stop_after,
        )

    sol = attempt_problem.solve(
        stage="polish",
        time_limit_s=time_limit_s,
        collect_stats=True,
        solution_callback_factory=callback_factory,
        validate_inputs=False,
    )
    runtime = time.perf_counter() - start
    if sol.status in ("OPTIMAL", "FEASIBLE") and sol.grid:
        pool.add(
            SolutionRecord(
                objective_value=sol.objective_value,
                grid=sol.grid,
                status=sol.status,
                attempt=attempt,
                seed=seed,
                time_s=runtime,
                stage="final",
            )
        )
    return (
        AttemptReport(
            attempt=attempt,
            seed=seed,
            status=sol.status,
            runtime_s=runtime,
            objective_value=sol.objective_value,
            stage_reports=sol.stage_reports,
            notes=sol.notes,
        ),
        sol,
    )


def _best_solution_from_attempts(
    solutions: List[SSTSolution],
) -> Optional[SSTSolution]:
    best_solution = None
    best_obj = None
    for sol in solutions:
        if sol.status not in ("OPTIMAL", "FEASIBLE"):
            continue
        obj = sol.objective_value if sol.objective_value is not None else float("inf")
        if best_obj is None or obj < best_obj:
            best_obj = obj
            best_solution = sol
    return best_solution


def _overall_status(
    attempts: List[AttemptReport], best_solution: Optional[SSTSolution]
) -> str:
    if best_solution is not None:
        return best_solution.status
    if attempts and all(attempt.status == "INFEASIBLE" for attempt in attempts):
        return "INFEASIBLE"
    if attempts:
        return attempts[-1].status
    return "UNKNOWN"


def solve_single_best(
    problem: SSTProblem,
    *,
    time_limit_s: Optional[float] = None,
    stop_token: Optional[StopToken] = None,
    max_solutions_stored: int = 200,
    num_search_workers: Optional[int] = None,
    random_seed: Optional[int] = None,
    deterministic: bool = False,
) -> SolveResult:
    errors = _validation_result(problem)
    if errors:
        return _invalid_result(errors)
    workers = 1 if deterministic else (num_search_workers or problem.num_search_workers)
    seed = 1 if deterministic else (random_seed or problem.random_seed)
    pool = SolutionPool(max_solutions_stored)
    start = time.perf_counter()
    attempt_report, attempt_solution = _attempt_solve(
        problem,
        attempt=0,
        seed=seed,
        time_limit_s=time_limit_s,
        num_search_workers=workers,
        pool=pool,
        stop_token=stop_token,
        on_improvement_only=True,
        stop_after=None,
    )
    elapsed = time.perf_counter() - start
    best_solution = _best_solution_from_attempts([attempt_solution])
    status = _overall_status([attempt_report], best_solution)
    return SolveResult(
        best_solution=best_solution,
        solutions_pool=pool.top(),
        attempts=[attempt_report],
        status=status,
        elapsed_s=elapsed,
    )


def solve_timed(
    problem: SSTProblem,
    *,
    total_time_budget_s: float,
    per_attempt_cut_time_s: Optional[float] = None,
    stop_token: Optional[StopToken] = None,
    max_solutions_stored: int = 200,
    num_search_workers: Optional[int] = None,
    base_seed: Optional[int] = None,
    deterministic: bool = False,
) -> SolveResult:
    errors = _validation_result(problem)
    if errors:
        return _invalid_result(errors)
    workers = 1 if deterministic else (num_search_workers or problem.num_search_workers)
    seed_base = 1 if deterministic else (base_seed or problem.random_seed)
    pool = SolutionPool(max_solutions_stored)
    attempts: List[AttemptReport] = []
    solutions: List[SSTSolution] = []
    start = time.perf_counter()
    attempt = 0
    while True:
        if stop_token and stop_token.stop_requested():
            break
        elapsed = time.perf_counter() - start
        remaining = total_time_budget_s - elapsed
        if remaining <= 0:
            break
        time_limit_s = (
            min(per_attempt_cut_time_s, remaining)
            if per_attempt_cut_time_s
            else remaining
        )
        attempt_report, attempt_solution = _attempt_solve(
            problem,
            attempt=attempt,
            seed=seed_base + attempt,
            time_limit_s=time_limit_s,
            num_search_workers=workers,
            pool=pool,
            stop_token=stop_token,
            on_improvement_only=True,
            stop_after=None,
        )
        attempts.append(attempt_report)
        solutions.append(attempt_solution)
        attempt += 1
    elapsed = time.perf_counter() - start
    best_solution = _best_solution_from_attempts(solutions)
    status = _overall_status(attempts, best_solution)
    return SolveResult(
        best_solution=best_solution,
        solutions_pool=pool.top(),
        attempts=attempts,
        status=status,
        elapsed_s=elapsed,
    )


def solve_n_best(
    problem: SSTProblem,
    *,
    n_best: int,
    per_attempt_cut_time_s: Optional[float] = None,
    stop_token: Optional[StopToken] = None,
    max_solutions_stored: int = 200,
    num_search_workers: Optional[int] = None,
    base_seed: Optional[int] = None,
    deterministic: bool = False,
) -> SolveResult:
    errors = _validation_result(problem)
    if errors:
        return _invalid_result(errors)
    pool_limit = max(max_solutions_stored, n_best)
    pool = SolutionPool(pool_limit)
    workers = 1 if deterministic else (num_search_workers or problem.num_search_workers)
    seed_base = 1 if deterministic else (base_seed or problem.random_seed)
    attempts: List[AttemptReport] = []
    solutions: List[SSTSolution] = []
    start = time.perf_counter()
    attempt = 0
    stalled = 0
    while len(pool) < n_best:
        if stop_token and stop_token.stop_requested():
            break
        pool_size_before = len(pool)
        attempt_report, attempt_solution = _attempt_solve(
            problem,
            attempt=attempt,
            seed=seed_base + attempt,
            time_limit_s=per_attempt_cut_time_s,
            num_search_workers=workers,
            pool=pool,
            stop_token=stop_token,
            on_improvement_only=True,
            stop_after=n_best,
        )
        attempts.append(attempt_report)
        solutions.append(attempt_solution)
        attempt += 1
        if len(pool) == pool_size_before:
            stalled += 1
        else:
            stalled = 0
        if stalled >= 2:
            break
        if per_attempt_cut_time_s is None and attempt > n_best:
            break
    elapsed = time.perf_counter() - start
    best_solution = _best_solution_from_attempts(solutions)
    status = _overall_status(attempts, best_solution)
    return SolveResult(
        best_solution=best_solution,
        solutions_pool=pool.top(n_best),
        attempts=attempts,
        status=status,
        elapsed_s=elapsed,
    )


__all__ = [
    "AttemptReport",
    "SolutionRecord",
    "SolveResult",
    "StopToken",
    "solve_n_best",
    "solve_single_best",
    "solve_timed",
]
