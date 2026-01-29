import pytest

from ortools.sat.python import cp_model

from sst.rules.base import _bool_neq


pytestmark = pytest.mark.unit


def _is_feasible(a_val: int, b_val: int, viol_val: int) -> bool:
    model = cp_model.CpModel()
    a = model.NewBoolVar("a")
    b = model.NewBoolVar("b")
    viol = _bool_neq(model, a, b, "viol")
    model.Add(a == a_val)
    model.Add(b == b_val)
    model.Add(viol == viol_val)
    solver = cp_model.CpSolver()
    status = solver.Solve(model)
    return status in (cp_model.OPTIMAL, cp_model.FEASIBLE)


def test_bool_neq_equivalence():
    for a_val in (0, 1):
        for b_val in (0, 1):
            expected = 1 if a_val != b_val else 0
            assert _is_feasible(a_val, b_val, expected)
            assert not _is_feasible(a_val, b_val, 1 - expected)
