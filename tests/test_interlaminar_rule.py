import pytest

from sst_cp_sat import CouplingRule, InterlaminarShearRule, RuleConfig, SSTProblem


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


def test_interlaminar_does_not_require_adjacency():
    rule = InterlaminarShearRule(RuleConfig(mode="SOFT", weight=1))
    coupling = CouplingRule(RuleConfig(mode="SOFT", weight=1))
    coupling_legacy = CouplingRule(
        RuleConfig(mode="SOFT", weight=1, params={"impl": "legacy_adjacency"})
    )
    problem = SSTProblem(
        T=[1],
        targets=[{"0": 1, "90": 0, "+45": 0, "-45": 0}],
        rules=[rule],
        num_search_workers=1,
        random_seed=1,
    )
    assert problem._needs_adjacency([rule]) is False
    assert problem._needs_adjacency([coupling]) is False
    assert problem._needs_adjacency([coupling_legacy]) is True


def test_interlaminar_soft_allows_orthogonal_adjacency():
    rule = InterlaminarShearRule(RuleConfig(mode="SOFT", weight=1))
    sol = _solve_case(
        [2],
        rules=[rule],
        targets=[{"0": 1, "90": 1, "+45": 0, "-45": 0}],
        fixed_grid=[["0"], ["90"]],
    )
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    assert sol.rule_report["InterlaminarShear"]["count"] > 0


def test_interlaminar_hard_forbids_orthogonal_adjacency():
    rule = InterlaminarShearRule(RuleConfig(mode="HARD"))
    sol = _solve_case(
        [2],
        rules=[rule],
        targets=[{"0": 1, "90": 1, "+45": 0, "-45": 0}],
        fixed_grid=[["0"], ["90"]],
    )
    assert sol.status == "INFEASIBLE"
