import pytest

from sst_cp_sat import RuleConfig, SSTProblem, validate_solution
from sst.rules.orientation_percentage import OrientationPercentageRule


@pytest.mark.unit
def test_orientation_percentage_hard_exact_quarters():
    rule = OrientationPercentageRule(
        RuleConfig(mode="HARD", params={"min_pct": 0.25, "max_pct": 0.25})
    )
    targets = [{"0": 1, "90": 1, "+45": 1, "-45": 1}]
    problem = SSTProblem(
        T=[4],
        targets=targets,
        rules=[rule],
        num_search_workers=1,
        random_seed=5,
    )
    sol = problem.solve(stage="polish", time_limit_s=0.2)
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    errors = validate_solution([4], sol.grid, targets=targets)
    assert errors == []
    counts = {"0": 0, "90": 0, "+45": 0, "-45": 0}
    for r in range(len(sol.grid)):
        val = sol.grid[r][0]
        if val != "DROP":
            counts[val] += 1
    assert all(value == 1 for value in counts.values())
