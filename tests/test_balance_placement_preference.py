import pytest

from sst_cp_sat import BalanceRule, RuleConfig, SSTProblem


pytestmark = pytest.mark.unit


def _solve_penalty(grid):
    rules = [BalanceRule(RuleConfig(mode="SOFT", weight=1))]
    targets = [{"0": 0, "90": 0, "+45": 4, "-45": 2}]
    problem = SSTProblem(
        T=[6],
        targets=targets,
        rules=rules,
        num_search_workers=1,
        random_seed=1,
    )
    sol = problem.solve(
        stage="polish",
        time_limit_s=0.2,
        fixed_grid=grid,
        adjacency_band_k=None,
        explain_infeasibility=False,
    )
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    return sol.rule_report["Balance"]["penalty"]


def test_balance_soft_prefers_unbalanced_near_midplane():
    near_surface = [
        ["+45"],
        ["+45"],
        ["+45"],
        ["+45"],
        ["-45"],
        ["-45"],
    ]
    near_midplane = [
        ["+45"],
        ["-45"],
        ["+45"],
        ["+45"],
        ["+45"],
        ["-45"],
    ]
    penalty_surface = _solve_penalty(near_surface)
    penalty_midplane = _solve_penalty(near_midplane)
    assert penalty_surface > penalty_midplane

