import pytest

from sst_cp_sat import RuleConfig, SSTProblem
from sst.rules.dropoff_strategy import DropOffStrategyRule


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


def test_dropoff_midplane_symmetry_penalizes_asymmetry():
    rule = DropOffStrategyRule(
        RuleConfig(
            mode="SOFT",
            weight=1,
            params={
                "strategy_id": "SYMMETRIC_UNIFORM",
                "midplane_weight": 1,
                "anti_package_weight": 0,
                "binned_weight": 0,
                "cumulative_weight": 0,
                "surface_weight": 0,
                "stagger_weight": 0,
                "balance_weight": 0,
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
    assert (
        sol_asym.rule_report["DropOffStrategy"]["penalty"]
        > sol_sym.rule_report["DropOffStrategy"]["penalty"]
    )
