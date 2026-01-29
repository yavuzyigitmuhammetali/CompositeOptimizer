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


def test_dropoff_overflow_guard_scales_weights():
    rule = DropOffStrategyRule(
        RuleConfig(
            mode="SOFT",
            weight=10**18,
            params={"strategy_id": "FAST"},
        )
    )
    targets = [
        {"0": 4, "90": 0, "+45": 0, "-45": 0},
        {"0": 2, "90": 0, "+45": 0, "-45": 0},
    ]
    sol = _solve_case([4, 2], rules=[rule], targets=targets)
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    note = sol.notes.get("DropOffStrategy", "")
    assert "scaled" in note.lower()


def test_dropoff_scaling_can_disable_drop_off_when_objective_limit_is_tiny(monkeypatch):
    import sst.rules.dropoff_strategy as ds

    monkeypatch.setattr(ds, "_MAX_SAFE_OBJ", 10)
    rule = DropOffStrategyRule(
        RuleConfig(
            mode="SOFT",
            weight=10,
            params={
                "strategy_id": "FAST",
                "surface_guard_rows": 2,
            },
        )
    )
    targets = [
        {"0": 20, "90": 0, "+45": 0, "-45": 0},
        {"0": 10, "90": 0, "+45": 0, "-45": 0},
    ]
    sol = _solve_case([20, 10], rules=[rule], targets=targets)
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    note = sol.notes.get("DropOffStrategy", "")
    assert "scaling/caps reduced base weight to 0" in note.lower()
