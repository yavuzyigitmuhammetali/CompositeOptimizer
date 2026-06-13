import pytest

from sst_cp_sat import NoSurfaceDropRule, RuleConfig, SSTProblem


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


def _counts_from_grid(grid, panel):
    counts = {"0": 0, "90": 0, "+45": 0, "-45": 0}
    for row in grid:
        val = row[panel]
        if val in counts:
            counts[val] += 1
    return counts


def test_no_surface_drop_hard_blocks_surface_drop():
    rule = NoSurfaceDropRule(RuleConfig(mode="HARD", params={"n_surface": 2}))
    grid_drop_top = [
        ["+45", "DROP"],
        ["+45", "+45"],
        ["+45", "+45"],
    ]
    targets = [
        _counts_from_grid(grid_drop_top, 0),
        _counts_from_grid(grid_drop_top, 1),
    ]
    sol = _solve_case([3, 2], rules=[rule], targets=targets, fixed_grid=grid_drop_top)
    assert sol.status == "INFEASIBLE"

    grid_drop_second = [
        ["+45", "+45"],
        ["+45", "DROP"],
        ["+45", "+45"],
    ]
    targets = [
        _counts_from_grid(grid_drop_second, 0),
        _counts_from_grid(grid_drop_second, 1),
    ]
    sol = _solve_case(
        [3, 2], rules=[rule], targets=targets, fixed_grid=grid_drop_second
    )
    assert sol.status == "INFEASIBLE"

    grid_drop_bottom = [
        ["+45", "+45"],
        ["+45", "+45"],
        ["+45", "DROP"],
    ]
    targets = [
        _counts_from_grid(grid_drop_bottom, 0),
        _counts_from_grid(grid_drop_bottom, 1),
    ]
    sol = _solve_case(
        [3, 2], rules=[rule], targets=targets, fixed_grid=grid_drop_bottom
    )
    assert sol.status in ("OPTIMAL", "FEASIBLE")


def test_no_surface_drop_soft_profiles():
    linear = NoSurfaceDropRule(
        RuleConfig(mode="SOFT", weight=5, params={"n_surface": 2, "profile": "linear"})
    )
    flat = NoSurfaceDropRule(
        RuleConfig(mode="SOFT", weight=5, params={"n_surface": 2, "profile": "flat"})
    )
    grid_drop_top = [
        ["+45", "DROP"],
        ["+45", "+45"],
        ["+45", "+45"],
    ]
    targets_top = [
        _counts_from_grid(grid_drop_top, 0),
        _counts_from_grid(grid_drop_top, 1),
    ]
    sol_top = _solve_case(
        [3, 2], rules=[linear], targets=targets_top, fixed_grid=grid_drop_top
    )
    grid_drop_second = [
        ["+45", "+45"],
        ["+45", "DROP"],
        ["+45", "+45"],
    ]
    targets_second = [
        _counts_from_grid(grid_drop_second, 0),
        _counts_from_grid(grid_drop_second, 1),
    ]
    sol_second = _solve_case(
        [3, 2], rules=[linear], targets=targets_second, fixed_grid=grid_drop_second
    )
    assert (
        sol_top.rule_report["NoSurfaceDrop"]["penalty"]
        > sol_second.rule_report["NoSurfaceDrop"]["penalty"]
    )

    sol_flat_top = _solve_case(
        [3, 2], rules=[flat], targets=targets_top, fixed_grid=grid_drop_top
    )
    sol_flat_second = _solve_case(
        [3, 2], rules=[flat], targets=targets_second, fixed_grid=grid_drop_second
    )
    assert (
        sol_flat_top.rule_report["NoSurfaceDrop"]["penalty"]
        == sol_flat_second.rule_report["NoSurfaceDrop"]["penalty"]
    )


def test_no_surface_drop_soft_linear_penalty_values():
    rule = NoSurfaceDropRule(
        RuleConfig(mode="SOFT", weight=5, params={"n_surface": 2, "profile": "linear"})
    )
    grid_drop_top = [
        ["+45", "DROP"],
        ["+45", "+45"],
    ]
    targets_top = [_counts_from_grid(grid_drop_top, 0)]
    targets_top.append(_counts_from_grid(grid_drop_top, 1))
    sol_top = _solve_case(
        [2, 1], rules=[rule], targets=targets_top, fixed_grid=grid_drop_top
    )
    assert sol_top.rule_report["NoSurfaceDrop"]["penalty"] == 10

    grid_drop_second = [
        ["+45", "+45"],
        ["+45", "DROP"],
    ]
    targets_second = [_counts_from_grid(grid_drop_second, 0)]
    targets_second.append(_counts_from_grid(grid_drop_second, 1))
    sol_second = _solve_case(
        [2, 1], rules=[rule], targets=targets_second, fixed_grid=grid_drop_second
    )
    assert sol_second.rule_report["NoSurfaceDrop"]["penalty"] == 5
