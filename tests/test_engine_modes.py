import pytest

from sst.solve import solve_n_best, solve_single_best, solve_timed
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
        deterministic=True,
    )
    assert result.best_solution is not None
    assert result.best_solution.status in ("OPTIMAL", "FEASIBLE")
    assert 1 <= len(result.solutions_pool) <= 2
