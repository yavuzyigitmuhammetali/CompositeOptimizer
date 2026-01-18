import pytest

from sst_cp_sat import CouplingRule, RuleConfig, SSTProblem
from sst.rules.same_angle_adjacency import SameAngleAdjacencyRule


pytestmark = pytest.mark.unit


def _solve_case(T, *, rules, targets, fixed_grid):
    problem = SSTProblem(
        T=T,
        targets=targets,
        rules=rules,
        num_search_workers=1,
        random_seed=1,
    )
    return problem.solve(
        stage="polish",
        time_limit_s=0.2,
        fixed_grid=fixed_grid,
        adjacency_band_k=None,
        explain_infeasibility=False,
    )


def test_same_angle_does_not_require_adjacency():
    rule = SameAngleAdjacencyRule(RuleConfig(mode="SOFT", weight=1))
    coupling = CouplingRule(RuleConfig(mode="SOFT", weight=1))
    problem = SSTProblem(
        T=[1],
        targets=[{"0": 1, "90": 0, "+45": 0, "-45": 0}],
        rules=[rule],
        num_search_workers=1,
        random_seed=1,
    )
    assert problem._needs_adjacency([rule]) is False
    assert problem._needs_adjacency([coupling]) is True


def test_same_angle_penalty_ordering():
    rule = SameAngleAdjacencyRule(RuleConfig(mode="SOFT", weight=1))
    case_a = _solve_case(
        [3],
        rules=[rule],
        targets=[{"0": 0, "90": 3, "+45": 0, "-45": 0}],
        fixed_grid=[["90"], ["90"], ["90"]],
    )
    case_b = _solve_case(
        [3],
        rules=[rule],
        targets=[{"0": 1, "90": 2, "+45": 0, "-45": 0}],
        fixed_grid=[["90"], ["90"], ["0"]],
    )
    case_c = _solve_case(
        [3],
        rules=[rule],
        targets=[{"0": 1, "90": 1, "+45": 0, "-45": 1}],
        fixed_grid=[["90"], ["-45"], ["0"]],
    )
    assert case_a.rule_report["SameAngleAdjacency"]["count"] == 2
    assert case_b.rule_report["SameAngleAdjacency"]["count"] == 1
    assert case_c.rule_report["SameAngleAdjacency"]["count"] == 0


def test_same_angle_soft_allows_feasible_solution():
    rule = SameAngleAdjacencyRule(RuleConfig(mode="SOFT", weight=1))
    sol = _solve_case(
        [4],
        rules=[rule],
        targets=[{"0": 1, "90": 1, "+45": 1, "-45": 1}],
        fixed_grid=None,
    )
    assert sol.status in ("OPTIMAL", "FEASIBLE")
