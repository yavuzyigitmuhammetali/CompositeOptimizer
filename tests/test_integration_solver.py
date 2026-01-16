import pytest

from sst_cp_sat import (
    BalanceRule,
    ExternalPliesRule,
    MaxGroupingRule,
    RuleConfig,
    SSTProblem,
    SymmetryRule,
    validate_solution,
)
from tests.utils import external_plies_ok, is_balanced, is_symmetric, max_contiguity


def _build_rules():
    return [
        SymmetryRule(RuleConfig(mode="HARD")),
        BalanceRule(RuleConfig(mode="HARD")),
        MaxGroupingRule(RuleConfig(mode="HARD", params={"max_group": 3})),
        ExternalPliesRule(RuleConfig(mode="HARD")),
    ]


@pytest.mark.integration
def test_solver_hard_rules_respected():
    T = [12, 8]
    targets = [
        {"0": 2, "90": 2, "+45": 4, "-45": 4},
        {"0": 2, "90": 2, "+45": 2, "-45": 2},
    ]
    problem = SSTProblem(
        T=T,
        targets=targets,
        rules=_build_rules(),
        num_search_workers=1,
        random_seed=7,
    )
    sol = problem.solve(stage="polish", time_limit_s=0.2)
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    assert validate_solution(T, sol.grid, targets=targets) == []
    assert is_symmetric(sol.grid)
    assert is_balanced(sol.grid)
    assert max_contiguity(sol.grid) <= 3
    assert external_plies_ok(sol.grid)


@pytest.mark.robustness
def test_solver_reproducible_with_seed():
    T = [8]
    targets = [{"0": 2, "90": 2, "+45": 2, "-45": 2}]
    rules = _build_rules()
    problem = SSTProblem(
        T=T,
        targets=targets,
        rules=rules,
        num_search_workers=1,
        random_seed=3,
    )
    sol_a = problem.solve(stage="polish", time_limit_s=0.2)
    sol_b = problem.solve(stage="polish", time_limit_s=0.2)
    assert sol_a.status in ("OPTIMAL", "FEASIBLE")
    assert sol_b.status in ("OPTIMAL", "FEASIBLE")
    assert sol_a.grid == sol_b.grid


@pytest.mark.robustness
def test_solver_multi_worker_metrics_stable():
    T = [12, 8]
    targets = [
        {"0": 2, "90": 2, "+45": 4, "-45": 4},
        {"0": 2, "90": 2, "+45": 2, "-45": 2},
    ]
    rules = _build_rules()
    problem = SSTProblem(
        T=T,
        targets=targets,
        rules=rules,
        num_search_workers=8,
        random_seed=9,
    )
    sol_a = problem.solve(stage="polish", time_limit_s=0.2)
    sol_b = problem.solve(stage="polish", time_limit_s=0.2)
    assert sol_a.status in ("OPTIMAL", "FEASIBLE")
    assert sol_b.status in ("OPTIMAL", "FEASIBLE")
    assert validate_solution(T, sol_a.grid, targets=targets) == []
    assert validate_solution(T, sol_b.grid, targets=targets) == []
    assert is_symmetric(sol_a.grid) and is_symmetric(sol_b.grid)
    assert is_balanced(sol_a.grid) and is_balanced(sol_b.grid)
    assert max_contiguity(sol_a.grid) <= 3
    assert max_contiguity(sol_b.grid) <= 3
    assert external_plies_ok(sol_a.grid) and external_plies_ok(sol_b.grid)


@pytest.mark.slow
@pytest.mark.integration
def test_solver_pass_rate_across_seeds():
    T = [12, 8]
    targets = [
        {"0": 2, "90": 2, "+45": 4, "-45": 4},
        {"0": 2, "90": 2, "+45": 2, "-45": 2},
    ]
    rules = _build_rules()
    passes = 0
    total = 10
    for seed in range(total):
        problem = SSTProblem(
            T=T,
            targets=targets,
            rules=rules,
            num_search_workers=1,
            random_seed=seed,
        )
        sol = problem.solve(stage="polish", time_limit_s=0.2)
        if sol.status not in ("OPTIMAL", "FEASIBLE"):
            continue
        if validate_solution(T, sol.grid, targets=targets):
            continue
        if not (is_symmetric(sol.grid) and is_balanced(sol.grid)):
            continue
        passes += 1
    pass_rate = passes / total
    assert pass_rate >= 0.9
