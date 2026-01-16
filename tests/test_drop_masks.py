import pytest

from sst_cp_sat import RuleConfig, SSTProblem, SymmetryRule, validate_solution
from sst_scoring import score_sst

from tests.utils import drop_monotonic, is_symmetric


@pytest.mark.integration
def test_drop_monotonicity_across_panels():
    T = [6, 4, 2]
    targets = [
        {"0": 2, "90": 2, "+45": 1, "-45": 1},
        {"0": 2, "90": 2, "+45": 0, "-45": 0},
        {"0": 1, "90": 1, "+45": 0, "-45": 0},
    ]
    problem = SSTProblem(
        T=T,
        targets=targets,
        num_search_workers=1,
        random_seed=11,
    )
    sol = problem.solve(stage="polish", time_limit_s=0.2)
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    assert validate_solution(T, sol.grid, targets=targets) == []
    assert drop_monotonic(sol.grid)


@pytest.mark.integration
def test_drop_symmetry_when_enabled():
    T = [6, 4, 2]
    targets = [
        {"0": 2, "90": 2, "+45": 2, "-45": 0},
        {"0": 2, "90": 2, "+45": 0, "-45": 0},
        {"0": 2, "90": 0, "+45": 0, "-45": 0},
    ]
    rules = [SymmetryRule(RuleConfig(mode="HARD"))]
    problem = SSTProblem(
        T=T,
        targets=targets,
        rules=rules,
        num_search_workers=1,
        random_seed=13,
    )
    sol = problem.solve(stage="polish", time_limit_s=0.2)
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    assert is_symmetric(sol.grid)


@pytest.mark.unit
def test_drop_event_penalty_scoring():
    grid = [
        ["0", "0", "0"],
        ["0", "0", "DROP"],
        ["0", "DROP", "DROP"],
        ["0", "DROP", "DROP"],
    ]
    metrics = score_sst(grid, T=[4, 2, 1], drop_window=3, drop_k=0)
    assert metrics.drop_event_excess > 0
