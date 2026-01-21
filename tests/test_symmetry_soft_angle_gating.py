import pytest
from ortools.sat.python import cp_model

from sst_cp_sat import RuleConfig, SymmetryRule

pytestmark = pytest.mark.unit


def _solve_symmetry_soft_objective(R, P, weight, constrain_fn, *, gate_on_joint=False):
    model = cp_model.CpModel()
    angle = [model.NewIntVar(0, 3, f"angle_{r}") for r in range(R)]
    active = [
        [model.NewBoolVar(f"active_{r}_{p}") for p in range(P)]
        for r in range(R)
    ]

    constrain_fn(model, angle, active)

    params = {}
    if gate_on_joint:
        params["gate_angle_on_joint_activity"] = True
    rule = SymmetryRule(RuleConfig(mode="SOFT", weight=weight, params=params))
    penalties = rule.add_soft(model, {"angle": angle, "active": active}, {"R": R, "P": P})
    model.Minimize(sum(var * w for var, w in penalties))

    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 1
    status = solver.Solve(model)
    assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    return int(solver.ObjectiveValue())


def test_soft_symmetry_angle_mismatch_not_penalized_without_joint_activity_when_gated():
    R = 4
    P = 2
    weight = 10

    def constrain(model, angle, active):
        model.Add(angle[1] != angle[2])
        for p in range(P):
            model.Add(active[1][p] == 0)
            model.Add(active[2][p] == 0)

    objective = _solve_symmetry_soft_objective(
        R, P, weight, constrain, gate_on_joint=True
    )
    assert objective == 0


def test_soft_symmetry_angle_mismatch_penalized_with_joint_activity_when_gated():
    R = 4
    P = 2
    weight = 10
    r = 1
    mirror = 2

    def constrain(model, angle, active):
        model.Add(angle[r] != angle[mirror])
        model.Add(active[r][0] == 1)
        model.Add(active[mirror][0] == 1)
        model.Add(active[r][1] == 0)
        model.Add(active[mirror][1] == 0)

    objective = _solve_symmetry_soft_objective(
        R, P, weight, constrain, gate_on_joint=True
    )
    dist_weight = abs(2 * r - (R - 1)) + 1
    assert objective >= weight * dist_weight


def test_soft_symmetry_angle_mismatch_penalized_without_joint_activity_by_default():
    R = 4
    P = 2
    weight = 10
    r = 1
    mirror = 2

    def constrain(model, angle, active):
        model.Add(angle[r] != angle[mirror])
        for p in range(P):
            model.Add(active[r][p] == 0)
            model.Add(active[mirror][p] == 0)

    objective = _solve_symmetry_soft_objective(R, P, weight, constrain)
    dist_weight = abs(2 * r - (R - 1)) + 1
    assert objective == weight * dist_weight
