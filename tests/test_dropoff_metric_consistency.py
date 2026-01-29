import pytest

from sst_cp_sat import RuleConfig, SSTProblem
from sst.rules.dropoff_strategy import DropOffStrategyRule
from sst.scoring.dropoff import drop_quality_metrics


pytestmark = pytest.mark.integration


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


def test_dropoff_metrics_correlate_with_penalties():
    rule = DropOffStrategyRule(
        RuleConfig(
            mode="SOFT",
            weight=1,
            params={"strategy_id": "FAST", "surface_weight": 0},
        )
    )
    targets = [
        {"0": 6, "90": 0, "+45": 0, "-45": 0},
        {"0": 3, "90": 0, "+45": 0, "-45": 0},
    ]
    clustered = [
        ["0", "DROP"],
        ["0", "DROP"],
        ["0", "DROP"],
        ["0", "0"],
        ["0", "0"],
        ["0", "0"],
    ]
    spaced = [
        ["0", "DROP"],
        ["0", "0"],
        ["0", "DROP"],
        ["0", "0"],
        ["0", "DROP"],
        ["0", "0"],
    ]

    sol_clustered = _solve_case([6, 3], rules=[rule], targets=targets, fixed_grid=clustered)
    sol_spaced = _solve_case([6, 3], rules=[rule], targets=targets, fixed_grid=spaced)
    assert sol_clustered.status in ("OPTIMAL", "FEASIBLE")
    assert sol_spaced.status in ("OPTIMAL", "FEASIBLE")

    metrics_clustered = drop_quality_metrics(clustered)
    metrics_spaced = drop_quality_metrics(spaced)
    adj_clustered = metrics_clustered["totals"]["adjacent_drop_pairs"]
    adj_spaced = metrics_spaced["totals"]["adjacent_drop_pairs"]
    assert adj_clustered > adj_spaced

    pen_clustered = sol_clustered.rule_report["DropOffStrategy"]["penalty"]
    pen_spaced = sol_spaced.rule_report["DropOffStrategy"]["penalty"]
    assert pen_clustered > pen_spaced


def test_midplane_symmetry_metric_correlates_with_penalty():
    rule = DropOffStrategyRule(
        RuleConfig(
            mode="SOFT",
            weight=1,
            params={
                "strategy_id": "SYMMETRIC_UNIFORM",
                "anti_package_weight": 0,
                "binned_weight": 0,
                "cumulative_weight": 0,
                "surface_weight": 0,
                "stagger_weight": 0,
                "balance_weight": 0,
                "midplane_weight": 1,
            },
        )
    )
    targets = [
        {"0": 6, "90": 0, "+45": 0, "-45": 0},
        {"0": 4, "90": 0, "+45": 0, "-45": 0},
    ]
    symmetric = [
        ["0", "DROP"],
        ["0", "0"],
        ["0", "0"],
        ["0", "0"],
        ["0", "0"],
        ["0", "DROP"],
    ]
    asymmetric = [
        ["0", "DROP"],
        ["0", "DROP"],
        ["0", "0"],
        ["0", "0"],
        ["0", "0"],
        ["0", "0"],
    ]

    sol_sym = _solve_case([6, 4], rules=[rule], targets=targets, fixed_grid=symmetric)
    sol_asym = _solve_case([6, 4], rules=[rule], targets=targets, fixed_grid=asymmetric)
    assert sol_sym.status in ("OPTIMAL", "FEASIBLE")
    assert sol_asym.status in ("OPTIMAL", "FEASIBLE")

    metrics_sym = drop_quality_metrics(symmetric)
    metrics_asym = drop_quality_metrics(asymmetric)
    viol_sym = metrics_sym["totals"]["midplane_symmetry_violations"]
    viol_asym = metrics_asym["totals"]["midplane_symmetry_violations"]
    assert viol_asym > viol_sym

    pen_sym = sol_sym.rule_report["DropOffStrategy"]["penalty"]
    pen_asym = sol_asym.rule_report["DropOffStrategy"]["penalty"]
    assert pen_asym > pen_sym
