import pytest

from sst_cp_sat import ExternalPliesRule, RuleConfig, SSTProblem


pytestmark = pytest.mark.unit


def _solve_case(T, *, rules, targets, fixed_grid=None, time_limit_s=0.3):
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
        fixed_grid=fixed_grid,
        adjacency_band_k=None,
        explain_infeasibility=False,
    )


def _counts_from_grid(grid):
    counts = {"0": 0, "90": 0, "+45": 0, "-45": 0}
    for row in grid:
        val = row[0]
        if val in counts:
            counts[val] += 1
    return counts


def test_external_plies_hard_plus_minus_order():
    rule = ExternalPliesRule(
        RuleConfig(
            mode="HARD",
            params={"allowed_orders": ["+45/-45"], "n_surface_plies": 2},
        )
    )
    sol = _solve_case(
        [6],
        rules=[rule],
        targets=[{"0": 1, "90": 1, "+45": 2, "-45": 2}],
    )
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    assert sol.grid[0][0] == "+45"
    assert sol.grid[1][0] == "-45"


def test_external_plies_hard_minus_plus_order():
    rule = ExternalPliesRule(
        RuleConfig(
            mode="HARD",
            params={"allowed_orders": ["-45/+45"], "n_surface_plies": 2},
        )
    )
    sol = _solve_case(
        [6],
        rules=[rule],
        targets=[{"0": 1, "90": 1, "+45": 2, "-45": 2}],
    )
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    assert sol.grid[0][0] == "-45"
    assert sol.grid[1][0] == "+45"


def test_external_plies_hard_both_orders():
    rule = ExternalPliesRule(
        RuleConfig(
            mode="HARD",
            params={"allowed_orders": ["+45/-45", "-45/+45"], "n_surface_plies": 2},
        )
    )
    sol = _solve_case(
        [6],
        rules=[rule],
        targets=[{"0": 1, "90": 1, "+45": 2, "-45": 2}],
    )
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    first = sol.grid[0][0]
    second = sol.grid[1][0]
    assert {first, second} == {"+45", "-45"}
    assert first != second


def test_external_plies_hard_infeasible_without_pm45():
    rule = ExternalPliesRule(
        RuleConfig(
            mode="HARD",
            params={"allowed_orders": ["+45/-45"], "n_surface_plies": 2},
        )
    )
    sol = _solve_case(
        [4],
        rules=[rule],
        targets=[{"0": 2, "90": 2, "+45": 0, "-45": 0}],
        time_limit_s=0.2,
    )
    assert sol.status == "INFEASIBLE"


def test_external_plies_soft_penalty_ordering():
    rule = ExternalPliesRule(
        RuleConfig(
            mode="SOFT",
            weight=1,
            params={"allowed_orders": ["+45/-45"], "n_surface_plies": 2},
        )
    )
    grids = {
        "good": [["+45"], ["-45"], ["0"], ["90"]],
        "reverse": [["-45"], ["+45"], ["0"], ["90"]],
        "same": [["+45"], ["+45"], ["0"], ["90"]],
        "bad2": [["+45"], ["90"], ["-45"], ["0"]],
        "bad1_bad2": [["0"], ["90"], ["+45"], ["-45"]],
    }
    penalties = {}
    for name, grid in grids.items():
        targets = [_counts_from_grid(grid)]
        sol = _solve_case(
            [4], rules=[rule], targets=targets, fixed_grid=grid, time_limit_s=0.2
        )
        assert sol.status in ("OPTIMAL", "FEASIBLE")
        penalties[name] = sol.rule_report["ExternalPlies"]["penalty"]

    assert penalties["good"] == 0
    assert penalties["reverse"] == 1
    assert penalties["same"] == 1
    assert penalties["bad2"] == 8
    assert penalties["bad1_bad2"] == 18
