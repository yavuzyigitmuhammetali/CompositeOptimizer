import pytest

from ortools.sat.python import cp_model

from sst.model.no_good import add_no_good_constraint


pytestmark = pytest.mark.unit


def _status_for(*, x_val: int, y_val: int, ban: bool) -> int:
    model = cp_model.CpModel()
    x = model.NewIntVar(0, 1, "x")
    y = model.NewIntVar(0, 1, "y")
    if ban:
        add_no_good_constraint(model, [(x, 0), (y, 0)], name_prefix="ban0")
    model.Add(x == int(x_val))
    model.Add(y == int(y_val))
    solver = cp_model.CpSolver()
    return solver.Solve(model)


def test_add_no_good_constraint_bans_exact_assignment():
    assert _status_for(x_val=0, y_val=0, ban=False) in (
        cp_model.FEASIBLE,
        cp_model.OPTIMAL,
    )
    assert _status_for(x_val=0, y_val=0, ban=True) == cp_model.INFEASIBLE

    # Neighboring assignments should remain feasible.
    assert _status_for(x_val=0, y_val=1, ban=True) in (
        cp_model.FEASIBLE,
        cp_model.OPTIMAL,
    )
    assert _status_for(x_val=1, y_val=0, ban=True) in (
        cp_model.FEASIBLE,
        cp_model.OPTIMAL,
    )
    assert _status_for(x_val=1, y_val=1, ban=True) in (
        cp_model.FEASIBLE,
        cp_model.OPTIMAL,
    )
