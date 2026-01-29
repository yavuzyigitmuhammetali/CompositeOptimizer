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
        RuleConfig(mode="SOFT", weight=1, params={"strategy_id": "FAST", "surface_guard_rows": 0})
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
        RuleConfig(mode="SOFT", weight=10, params={"strategy_id": "FAST", "surface_guard_rows": 0})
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
