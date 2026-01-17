import pytest

from sst_cp_sat import ExternalPliesRule, RuleConfig, SSTProblem


pytestmark = pytest.mark.unit


def _solve_case(T, *, rules, targets, fixed_grid=None):
    problem = SSTProblem(
        T=T,
        targets=targets,
        rules=rules,
        num_search_workers=1,
        random_seed=1,
    )
    return problem.solve(
        stage="polish",
        time_limit_s=0.3,
        fixed_grid=fixed_grid,
        adjacency_band_k=None,
        explain_infeasibility=False,
    )


def test_surface_plies_no_drop_both_surfaces_hard():
    rule = ExternalPliesRule(
        RuleConfig(
            mode="HARD",
            params={
                "n_surface_plies": 2,
                "both_surfaces": True,
                "require_no_drop": True,
                "allowed_surface_angles": ["+45", "-45"],
            },
        )
    )
    sol = _solve_case(
        [6, 4],
        rules=[rule],
        targets=[
            {"0": 1, "90": 1, "+45": 2, "-45": 2},
            {"0": 0, "90": 0, "+45": 2, "-45": 2},
        ],
    )
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    grid = sol.grid
    R = len(grid)
    surface_rows = [0, 1, R - 2, R - 1]
    for r in surface_rows:
        for p in range(2):
            assert grid[r][p] != "DROP"
            assert grid[r][p] in ("+45", "-45")
