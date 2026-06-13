import pytest

from sst_cp_sat import ExternalPliesRule, NoSurfaceDropRule, RuleConfig, SSTProblem


pytestmark = pytest.mark.integration


def _solve_case(T, *, rules, targets, time_limit_s=0.4):
    problem = SSTProblem(
        T=T,
        targets=targets,
        rules=rules,
        num_search_workers=1,
        random_seed=1,
    )
    return problem.solve(
        stage="polish",
        time_limit_s=time_limit_s,
        adjacency_band_k=None,
        explain_infeasibility=False,
    )


def test_surface_rules_hard_interaction():
    rules = [
        ExternalPliesRule(
            RuleConfig(
                mode="HARD",
                params={"allowed_orders": ["+45/-45"], "n_surface_plies": 2},
            )
        ),
        NoSurfaceDropRule(RuleConfig(mode="HARD", params={"n_surface": 2})),
    ]
    sol = _solve_case(
        [4, 2],
        rules=rules,
        targets=[
            {"0": 0, "90": 0, "+45": 2, "-45": 2},
            {"0": 0, "90": 0, "+45": 1, "-45": 1},
        ],
    )
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    grid = sol.grid
    assert grid[0][0] == "+45"
    assert grid[1][0] == "-45"
    assert grid[0][1] != "DROP"
    assert grid[1][1] != "DROP"
    assert grid[0][1] == "+45"
    assert grid[1][1] == "-45"


def test_surface_rules_soft_interaction():
    rules = [
        ExternalPliesRule(
            RuleConfig(
                mode="SOFT",
                weight=5,
                params={"allowed_orders": ["+45/-45"], "n_surface_plies": 2},
            )
        ),
        NoSurfaceDropRule(
            RuleConfig(
                mode="SOFT", weight=10, params={"n_surface": 2, "profile": "linear"}
            )
        ),
    ]
    sol = _solve_case(
        [4, 2],
        rules=rules,
        targets=[
            {"0": 0, "90": 0, "+45": 2, "-45": 2},
            {"0": 0, "90": 0, "+45": 1, "-45": 1},
        ],
    )
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    grid = sol.grid
    assert grid[0][1] != "DROP"
    assert grid[1][1] != "DROP"
    assert grid[0][1] == "+45"
    assert grid[1][1] == "-45"
