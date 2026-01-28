import pytest

from sst_cp_sat import RuleConfig, SSTProblem
from sst.rules.dropoff_strategy import DropOffStrategyRule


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
        RuleConfig(mode="SOFT", weight=1, params={"strategy_id": "FAST"})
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


def test_dropoff_strategy_binned_uniformity_prefers_uniform_bins():
    rule = DropOffStrategyRule(
        RuleConfig(
            mode="SOFT",
            weight=1,
            params={
                "strategy_id": "BALANCED",
                "bin_count": 4,
                "anti_package_weight": 0,
                "surface_weight": 0,
            },
        )
    )
    targets = [
        {"0": 8, "90": 0, "+45": 0, "-45": 0},
        {"0": 4, "90": 0, "+45": 0, "-45": 0},
    ]
    clustered = [
        ["0", "DROP"],
        ["0", "DROP"],
        ["0", "DROP"],
        ["0", "DROP"],
        ["0", "0"],
        ["0", "0"],
        ["0", "0"],
        ["0", "0"],
    ]
    soft = _solve_case([8, 4], rules=[rule], targets=targets)
    baseline = _solve_case([8, 4], rules=[rule], targets=targets, fixed_grid=clustered)
    assert soft.status in ("OPTIMAL", "FEASIBLE")
    assert baseline.status in ("OPTIMAL", "FEASIBLE")
    assert (
        baseline.rule_report["DropOffStrategy"]["penalty"]
        > soft.rule_report["DropOffStrategy"]["penalty"]
    )


def test_dropoff_strategy_stagger_reduces_overlap():
    rule = DropOffStrategyRule(
        RuleConfig(
            mode="SOFT",
            weight=1,
            params={
                "strategy_id": "MULTI_PANEL",
                "stagger_delta": 1,
                "anti_package_weight": 0,
                "cumulative_weight": 0,
                "surface_weight": 0,
            },
        )
    )
    targets = [
        {"0": 8, "90": 0, "+45": 0, "-45": 0},
        {"0": 6, "90": 0, "+45": 0, "-45": 0},
        {"0": 4, "90": 0, "+45": 0, "-45": 0},
    ]
    aligned = [
        ["0", "0", "0"],
        ["0", "0", "DROP"],
        ["0", "DROP", "DROP"],
        ["0", "0", "0"],
        ["0", "0", "DROP"],
        ["0", "DROP", "DROP"],
        ["0", "0", "0"],
        ["0", "0", "0"],
    ]
    soft = _solve_case([8, 6, 4], rules=[rule], targets=targets)
    baseline = _solve_case([8, 6, 4], rules=[rule], targets=targets, fixed_grid=aligned)
    assert soft.status in ("OPTIMAL", "FEASIBLE")
    assert baseline.status in ("OPTIMAL", "FEASIBLE")
    assert (
        baseline.rule_report["DropOffStrategy"]["penalty"]
        > soft.rule_report["DropOffStrategy"]["penalty"]
    )
