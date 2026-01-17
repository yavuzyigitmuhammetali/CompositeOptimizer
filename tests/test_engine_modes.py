import threading
import time

import pytest

from sst.solve import StopToken, solve_n_best, solve_single_best, solve_timed
from sst_cp_sat import RuleConfig, SSTProblem
from sst.rules.same_angle_adjacency import SameAngleAdjacencyRule


pytestmark = pytest.mark.integration


def _small_problem():
    targets = [{"0": 1, "90": 1, "+45": 1, "-45": 1}]
    rules = [SameAngleAdjacencyRule(RuleConfig(mode="SOFT", weight=1))]
    return SSTProblem(
        T=[4],
        targets=targets,
        rules=rules,
        num_search_workers=1,
        random_seed=2,
    )


def _single_solution_problem():
    targets = [{"0": 2, "90": 0, "+45": 0, "-45": 0}]
    return SSTProblem(
        T=[2],
        targets=targets,
        num_search_workers=1,
        random_seed=3,
    )


def test_engine_single_best_smoke():
    problem = _small_problem()
    result = solve_single_best(problem, time_limit_s=0.2, deterministic=True)
    assert result.best_solution is not None
    assert result.best_solution.status in ("OPTIMAL", "FEASIBLE")
    assert result.solutions_pool


def test_engine_timed_smoke():
    problem = _small_problem()
    result = solve_timed(
        problem,
        total_time_budget_s=0.3,
        per_attempt_cut_time_s=0.1,
        deterministic=True,
    )
    assert result.best_solution is not None
    assert result.best_solution.status in ("OPTIMAL", "FEASIBLE")
    assert result.attempts
    assert result.elapsed_s <= 1.0


def test_engine_n_best_smoke():
    problem = _small_problem()
    result = solve_n_best(
        problem,
        n_best=2,
        per_attempt_cut_time_s=0.1,
        slice_time_s=0.05,
        total_time_budget_s=0.2,
        max_attempts=2,
        deterministic=True,
    )
    assert result.best_solution is not None
    assert result.best_solution.status in ("OPTIMAL", "FEASIBLE")
    assert 1 <= len(result.solutions_pool) <= 2


def test_engine_stop_token_prevents_solve():
    problem = _small_problem()
    stop_token = StopToken()
    stop_token.request_stop()
    result = solve_single_best(
        problem,
        time_limit_s=0.2,
        slice_time_s=0.05,
        stop_token=stop_token,
        deterministic=True,
    )
    assert result.best_solution is None
    assert result.solutions_pool == []
    assert result.attempts == []
    assert result.status == "NO_SOLUTION_FOUND_YET"


def test_engine_n_best_unbounded_until_stop():
    problem = _single_solution_problem()
    stop_token = StopToken()
    result_holder = {}

    def run():
        result_holder["result"] = solve_n_best(
            problem,
            n_best=3,
            per_attempt_cut_time_s=0.05,
            slice_time_s=0.05,
            total_time_budget_s=0.3,
            max_attempts=2,
            stop_token=stop_token,
            deterministic=True,
        )

    thread = threading.Thread(target=run)
    thread.start()
    time.sleep(0.25)
    stop_token.request_stop()
    thread.join(timeout=1.0)
    assert not thread.is_alive()
    result = result_holder["result"]
    assert result.solutions_pool
    assert len(result.attempts) >= 1


@pytest.mark.slow
def test_engine_timed_uses_budget():
    problem = _small_problem()
    budget_s = 0.3
    result = solve_timed(
        problem,
        total_time_budget_s=budget_s,
        per_attempt_cut_time_s=0.1,
        slice_time_s=0.05,
        deterministic=True,
    )
    assert result.elapsed_s >= budget_s - 0.1


def test_engine_pool_uniqueness_and_cap():
    problem = _small_problem()
    result = solve_n_best(
        problem,
        n_best=5,
        total_time_budget_s=0.2,
        per_attempt_cut_time_s=0.05,
        slice_time_s=0.05,
        max_solutions_stored=2,
        deterministic=True,
    )
    assert result.solutions_pool
    assert len(result.solutions_pool) <= 2
    keys = {
        tuple(tuple(row) for row in record.grid) for record in result.solutions_pool
    }
    assert len(keys) == len(result.solutions_pool)
