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


def test_dropoff_lexicographic_surface_priority():
    rule = DropOffStrategyRule(
        RuleConfig(
            mode="SOFT",
            weight=1,
            params={
                "strategy_id": "BALANCED",
                "bin_count": 3,
                "cover_count": 1,
                "lexicographic": True,
                "anti_package_weight": 0,
                "binned_weight": 1,
                "surface_weight": 1,
                "cumulative_weight": 0,
                "stagger_weight": 0,
                "balance_weight": 0,
                "midplane_weight": 0,
            },
        )
    )
    targets = [
        {"0": 6, "90": 0, "+45": 0, "-45": 0},
        {"0": 3, "90": 0, "+45": 0, "-45": 0},
    ]
    surface_drop = [
        ["0", "DROP"],
        ["0", "0"],
        ["0", "DROP"],
        ["0", "0"],
        ["0", "DROP"],
        ["0", "0"],
    ]
    no_surface = [
        ["0", "0"],
        ["0", "DROP"],
        ["0", "DROP"],
        ["0", "DROP"],
        ["0", "0"],
        ["0", "0"],
    ]
    sol_surface = _solve_case([6, 3], rules=[rule], targets=targets, fixed_grid=surface_drop)
    sol_no_surface = _solve_case([6, 3], rules=[rule], targets=targets, fixed_grid=no_surface)
    assert sol_surface.status in ("OPTIMAL", "FEASIBLE")
    assert sol_no_surface.status in ("OPTIMAL", "FEASIBLE")
    assert sol_no_surface.objective_value < sol_surface.objective_value
    report = sol_no_surface.rule_report.get("DropOffStrategy", {})
    comp_penalties = report.get("components", {})
    if comp_penalties:
        comp_total = sum(v.get("penalty", 0) for v in comp_penalties.values())
        assert comp_total == report.get("penalty", 0)


def test_dropoff_lexicographic_fallback_note():
    rule = DropOffStrategyRule(
        RuleConfig(
            mode="SOFT",
            weight=10**8,
            params={
                "strategy_id": "BALANCED",
                "bin_count": 4,
                "cover_count": 2,
                "lexicographic": True,
                "anti_package_weight": 1,
                "binned_weight": 1,
                "surface_weight": 1,
                "cumulative_weight": 0,
                "stagger_weight": 0,
                "balance_weight": 0,
                "midplane_weight": 0,
            },
        )
    )
    targets = [
        {"0": 10, "90": 0, "+45": 0, "-45": 0},
        {"0": 5, "90": 0, "+45": 0, "-45": 0},
    ]
    sol = _solve_case([10, 5], rules=[rule], targets=targets)
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    note = sol.notes.get("DropOffStrategy", "")
    assert "lexicographic scaling exceeds" in note.lower()
