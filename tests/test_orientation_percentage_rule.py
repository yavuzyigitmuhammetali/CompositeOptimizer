import pytest

from sst_cp_sat import RuleConfig, SSTProblem, validate_solution
from sst.rules.orientation_percentage import OrientationPercentageRule


@pytest.mark.unit
def test_orientation_percentage_hard_uses_pm45_group():
    rule = OrientationPercentageRule(
        RuleConfig(mode="HARD", params={"min_pct": 0.08, "max_pct": 0.67})
    )
    targets = [{"0": 2, "90": 2, "+45": 8, "-45": 0}]
    problem = SSTProblem(
        T=[12],
        targets=targets,
        rules=[rule],
        num_search_workers=1,
        random_seed=5,
    )
    sol = problem.solve(stage="polish", time_limit_s=0.2)
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    errors = validate_solution([12], sol.grid, targets=targets)
    assert errors == []
