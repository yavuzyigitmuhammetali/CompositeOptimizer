import pytest

from sst_cp_sat import ExternalPliesRule, NoSurfaceDropRule, RuleConfig, SSTProblem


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
                "order_plus_minus": True,
                "order_minus_plus": True,
            },
        )
    )
    no_drop = NoSurfaceDropRule(
        RuleConfig(mode="HARD", params={"n_surface": 2})
    )
    sol = _solve_case(
        [6, 4],
        rules=[rule, no_drop],
        targets=[
            {"0": 1, "90": 1, "+45": 2, "-45": 2},
            {"0": 0, "90": 0, "+45": 2, "-45": 2},
        ],
    )
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    grid = sol.grid
    R = len(grid)
    for p in range(2):
        assert grid[0][p] != "DROP"
        assert grid[1][p] != "DROP"
    from tests.utils import external_plies_ok
    assert external_plies_ok(grid, both_surfaces=True)
