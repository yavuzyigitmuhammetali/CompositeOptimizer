import pytest

from sst_cp_sat import SSTProblem, validate_solution
from sst.solve.validation import InputValidator


@pytest.mark.integration
def test_drop_lock_respected_by_solver():
    T = [2, 1]
    locks = {(0, 1): "+45", (1, 1): "DROP"}
    targets = [
        {"0": 1, "90": 0, "+45": 1, "-45": 0},
        {"0": 0, "90": 0, "+45": 1, "-45": 0},
    ]
    problem = SSTProblem(
        T=T, locks=locks, targets=targets, num_search_workers=1, random_seed=2
    )
    sol = problem.solve(time_limit_s=0.2)
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    assert validate_solution(T, sol.grid, locks=locks, targets=targets) == []
    assert sol.grid[0][1] == "+45"
    assert sol.grid[1][1] == "DROP"


@pytest.mark.unit
def test_drop_lock_validator_conflict_with_capacity():
    errors = InputValidator.validate_feasibility(
        T=[1],
        locks={(0, 0): "DROP"},
        targets=[{"0": 1, "90": 0, "+45": 0, "-45": 0}],
    )
    assert any("available slots" in err for err in errors)
