import pytest

from sst_cp_sat import RuleConfig, SSTProblem
from sst.rules.dropoff_strategy import DropOffStrategyRule
from sst.scoring.dropoff import drop_quality_metrics


pytestmark = pytest.mark.integration


def _solve_case(T, *, rules, targets, fixed_grid=None, time_limit_s=0.4):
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


def test_dropoff_strategy_fast_prefers_non_packaged():
    rule = DropOffStrategyRule(
        RuleConfig(
            mode="SOFT",
            weight=1,
            params={"strategy_id": "FAST", "surface_guard_rows": 0},
        )
    )
    targets = [
        {"0": 6, "90": 0, "+45": 0, "-45": 0},
        {"0": 3, "90": 0, "+45": 0, "-45": 0},
    ]
    clustered = [
        ["0", "0"],
        ["0", "0"],
        ["0", "0"],
        ["0", "DROP"],
        ["0", "DROP"],
        ["0", "DROP"],
    ]
    soft = _solve_case([6, 3], rules=[rule], targets=targets)
    baseline = _solve_case([6, 3], rules=[rule], targets=targets, fixed_grid=clustered)
    assert soft.status in ("OPTIMAL", "FEASIBLE")
    assert baseline.status in ("OPTIMAL", "FEASIBLE")
    assert (
        baseline.rule_report["DropOffStrategy"]["penalty"]
        > soft.rule_report["DropOffStrategy"]["penalty"]
    )


def test_dropoff_strategy_sawtooth_improves_jaggedness_over_fast():
    T = [8, 6, 4, 2]  # drops: [2,2,2]
    targets = [
        {"0": 8, "90": 0, "+45": 0, "-45": 0},
        {"0": 6, "90": 0, "+45": 0, "-45": 0},
        {"0": 4, "90": 0, "+45": 0, "-45": 0},
        {"0": 2, "90": 0, "+45": 0, "-45": 0},
    ]
    fast_rule = DropOffStrategyRule(
        RuleConfig(
            mode="SOFT",
            weight=10,
            params={"strategy_id": "FAST", "surface_guard_rows": 0},
        )
    )
    saw_rule = DropOffStrategyRule(
        RuleConfig(
            mode="SOFT",
            weight=10,
            params={
                "strategy_id": "SAWTOOTH",
                "surface_guard_rows": 0,
                "valley_count_weight": 5,
                "valley_depth_weight": 1,
            },
        )
    )

    sol_fast = _solve_case(T, rules=[fast_rule], targets=targets)
    sol_saw = _solve_case(T, rules=[saw_rule], targets=targets)
    assert sol_fast.status in ("OPTIMAL", "FEASIBLE")
    assert sol_saw.status in ("OPTIMAL", "FEASIBLE")

    m_fast = drop_quality_metrics(sol_fast.grid, surface_guard_rows=0)["totals"]
    m_saw = drop_quality_metrics(sol_saw.grid, surface_guard_rows=0)["totals"]

    # Directional improvement: SAWTOOTH should create at least as many valleys as FAST.
    assert m_saw["valley_count"] >= m_fast["valley_count"]


def test_ply_drop_alternation_penalizes_monotone_same_angle_staircase():
    rule = DropOffStrategyRule(
        RuleConfig(
            mode="SOFT",
            weight=10,
            params={
                "strategy_id": "PLY_DROP_ALTERNATION",
                "surface_guard_rows": 0,
                "cross_boundary_weight": 1,
            },
        )
    )
    targets = [
        {"0": 0, "90": 3, "+45": 2, "-45": 0},
        {"0": 0, "90": 2, "+45": 2, "-45": 0},
        {"0": 0, "90": 1, "+45": 1, "-45": 0},
    ]
    bad = [
        ["90", "90", "90"],
        ["90", "90", "DROP"],
        ["90", "DROP", "DROP"],
        ["+45", "+45", "+45"],
        ["+45", "+45", "DROP"],
    ]
    good = [
        ["90", "90", "DROP"],
        ["90", "90", "90"],
        ["90", "DROP", "DROP"],
        ["+45", "+45", "+45"],
        ["+45", "+45", "DROP"],
    ]

    sol_bad = _solve_case([5, 4, 2], rules=[rule], targets=targets, fixed_grid=bad)
    sol_good = _solve_case([5, 4, 2], rules=[rule], targets=targets, fixed_grid=good)
    assert sol_bad.status in ("OPTIMAL", "FEASIBLE")
    assert sol_good.status in ("OPTIMAL", "FEASIBLE")
    assert (
        sol_bad.rule_report["DropOffStrategy"]["penalty"]
        > sol_good.rule_report["DropOffStrategy"]["penalty"]
    )


def test_ply_drop_alternation_live_solve_eliminates_alternation_conflicts():
    rule = DropOffStrategyRule(
        RuleConfig(
            mode="SOFT",
            weight=10,
            params={
                "strategy_id": "PLY_DROP_ALTERNATION",
                "surface_guard_rows": 0,
                "cross_boundary_weight": 1,
            },
        )
    )
    targets = [
        {"0": 0, "90": 3, "+45": 2, "-45": 0},
        {"0": 0, "90": 2, "+45": 2, "-45": 0},
        {"0": 0, "90": 1, "+45": 1, "-45": 0},
    ]

    sol = _solve_case([5, 4, 2], rules=[rule], targets=targets, time_limit_s=2.0)
    assert sol.status in ("OPTIMAL", "FEASIBLE")

    totals = drop_quality_metrics(sol.grid, surface_guard_rows=0)["totals"]
    assert totals["alternation_conflicts"] == 0
    assert totals["cross_boundary_same_angle"] == 0


def test_same_angle_order_break_prefers_broken_order_over_monotone_order():
    rule = DropOffStrategyRule(
        RuleConfig(
            mode="SOFT",
            weight=10,
            params={
                "strategy_id": "SAME_ANGLE_ORDER_BREAK",
                "surface_guard_rows": 0,
                "cross_boundary_weight": 1,
            },
        )
    )
    targets = [
        {"0": 0, "90": 3, "+45": 2, "-45": 0},
        {"0": 0, "90": 2, "+45": 2, "-45": 0},
        {"0": 0, "90": 1, "+45": 2, "-45": 0},
    ]
    monotone = [
        ["+45", "+45", "+45"],
        ["90", "90", "90"],
        ["90", "90", "DROP"],
        ["90", "DROP", "DROP"],
        ["+45", "+45", "+45"],
    ]
    broken = [
        ["+45", "+45", "+45"],
        ["90", "90", "90"],
        ["90", "DROP", "DROP"],
        ["90", "90", "DROP"],
        ["+45", "+45", "+45"],
    ]

    sol_monotone = _solve_case(
        [5, 4, 3], rules=[rule], targets=targets, fixed_grid=monotone
    )
    sol_broken = _solve_case(
        [5, 4, 3], rules=[rule], targets=targets, fixed_grid=broken
    )
    assert sol_monotone.status in ("OPTIMAL", "FEASIBLE")
    assert sol_broken.status in ("OPTIMAL", "FEASIBLE")
    assert (
        sol_monotone.rule_report["DropOffStrategy"]["penalty"]
        > sol_broken.rule_report["DropOffStrategy"]["penalty"]
    )


def test_same_angle_order_break_live_solve_eliminates_monotone_same_angle_triplets():
    rule = DropOffStrategyRule(
        RuleConfig(
            mode="SOFT",
            weight=10,
            params={
                "strategy_id": "SAME_ANGLE_ORDER_BREAK",
                "surface_guard_rows": 0,
                "cross_boundary_weight": 1,
            },
        )
    )
    targets = [
        {"0": 0, "90": 3, "+45": 2, "-45": 0},
        {"0": 0, "90": 2, "+45": 2, "-45": 0},
        {"0": 0, "90": 1, "+45": 2, "-45": 0},
    ]

    sol = _solve_case([5, 4, 3], rules=[rule], targets=targets, time_limit_s=2.0)
    assert sol.status in ("OPTIMAL", "FEASIBLE")

    totals = drop_quality_metrics(sol.grid, surface_guard_rows=0)["totals"]
    assert totals["same_angle_order_conflicts"] == 0


def test_same_angle_order_break_respects_custom_window_size():
    targets = [
        {"0": 0, "90": 5, "+45": 0, "-45": 0},
        {"0": 0, "90": 4, "+45": 0, "-45": 0},
        {"0": 0, "90": 3, "+45": 0, "-45": 0},
        {"0": 0, "90": 2, "+45": 0, "-45": 0},
        {"0": 0, "90": 1, "+45": 0, "-45": 0},
    ]
    monotone = [
        ["90", "90", "90", "90", "90"],
        ["90", "90", "90", "90", "DROP"],
        ["90", "90", "90", "DROP", "DROP"],
        ["90", "90", "DROP", "DROP", "DROP"],
        ["90", "DROP", "DROP", "DROP", "DROP"],
    ]
    rule_3 = DropOffStrategyRule(
        RuleConfig(
            mode="SOFT",
            weight=10,
            params={
                "strategy_id": "SAME_ANGLE_ORDER_BREAK",
                "surface_guard_rows": 0,
                "cross_boundary_weight": 1,
                "same_angle_order_window": 3,
            },
        )
    )
    rule_5 = DropOffStrategyRule(
        RuleConfig(
            mode="SOFT",
            weight=10,
            params={
                "strategy_id": "SAME_ANGLE_ORDER_BREAK",
                "surface_guard_rows": 0,
                "cross_boundary_weight": 1,
                "same_angle_order_window": 5,
            },
        )
    )

    sol_3 = _solve_case(
        [5, 4, 3, 2, 1], rules=[rule_3], targets=targets, fixed_grid=monotone
    )
    sol_5 = _solve_case(
        [5, 4, 3, 2, 1], rules=[rule_5], targets=targets, fixed_grid=monotone
    )
    assert sol_3.status in ("OPTIMAL", "FEASIBLE")
    assert sol_5.status in ("OPTIMAL", "FEASIBLE")
    assert (
        sol_3.rule_report["DropOffStrategy"]["penalty"]
        > sol_5.rule_report["DropOffStrategy"]["penalty"]
    )
