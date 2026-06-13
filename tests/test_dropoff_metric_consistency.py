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
            params={"strategy_id": "FAST", "surface_guard_rows": 0},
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

    sol_clustered = _solve_case(
        [6, 3], rules=[rule], targets=targets, fixed_grid=clustered
    )
    sol_spaced = _solve_case([6, 3], rules=[rule], targets=targets, fixed_grid=spaced)
    assert sol_clustered.status in ("OPTIMAL", "FEASIBLE")
    assert sol_spaced.status in ("OPTIMAL", "FEASIBLE")

    metrics_clustered = drop_quality_metrics(clustered, surface_guard_rows=0)
    metrics_spaced = drop_quality_metrics(spaced, surface_guard_rows=0)
    adj_clustered = metrics_clustered["totals"]["adjacent_drop_pairs"]
    adj_spaced = metrics_spaced["totals"]["adjacent_drop_pairs"]
    assert adj_clustered > adj_spaced

    pen_clustered = sol_clustered.rule_report["DropOffStrategy"]["penalty"]
    pen_spaced = sol_spaced.rule_report["DropOffStrategy"]["penalty"]
    assert pen_clustered > pen_spaced
