import pytest

from sst_cp_sat import CouplingRule, GeneralDisorientationRule, RuleConfig, SSTProblem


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


def test_general_disorientation_hard_forbids_pairs():
    rule = GeneralDisorientationRule(
        RuleConfig(mode="HARD", params={"max_delta_deg": 45})
    )
    bad_0_90 = _solve_case(
        [2],
        rules=[rule],
        targets=[{"0": 1, "90": 1, "+45": 0, "-45": 0}],
        fixed_grid=[["0"], ["90"]],
    )
    assert bad_0_90.status == "INFEASIBLE"

    bad_pm = _solve_case(
        [2],
        rules=[rule],
        targets=[{"0": 0, "90": 0, "+45": 1, "-45": 1}],
        fixed_grid=[["+45"], ["-45"]],
    )
    assert bad_pm.status == "INFEASIBLE"


def test_general_disorientation_hard_allows_pm45_when_enabled():
    rule = GeneralDisorientationRule(
        RuleConfig(
            mode="HARD",
            params={"max_delta_deg": 45, "allow_pm45_adjacency": True},
        )
    )
    ok_pm = _solve_case(
        [2],
        rules=[rule],
        targets=[{"0": 0, "90": 0, "+45": 1, "-45": 1}],
        fixed_grid=[["+45"], ["-45"]],
    )
    assert ok_pm.status in ("OPTIMAL", "FEASIBLE")


def test_general_disorientation_realized_adjacency_after_drop():
    rule = GeneralDisorientationRule(
        RuleConfig(mode="SOFT", weight=1, params={"max_delta_deg": 45})
    )
    grid = [
        ["0", "0"],
        ["+45", "DROP"],
        ["90", "90"],
    ]
    sol = _solve_case(
        [3, 2],
        rules=[rule],
        targets=[
            {"0": 1, "90": 1, "+45": 1, "-45": 0},
            {"0": 1, "90": 1, "+45": 0, "-45": 0},
        ],
        fixed_grid=grid,
    )
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    assert sol.rule_report["GeneralDisorientation"]["count"] == 1


def test_general_disorientation_soft_counts_violations_across_panels():
    rule = GeneralDisorientationRule(
        RuleConfig(mode="SOFT", weight=1, params={"max_delta_deg": 45})
    )
    grid = [
        ["0", "0"],
        ["90", "90"],
    ]
    sol = _solve_case(
        [2, 2],
        rules=[rule],
        targets=[
            {"0": 1, "90": 1, "+45": 0, "-45": 0},
            {"0": 1, "90": 1, "+45": 0, "-45": 0},
        ],
        fixed_grid=grid,
    )
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    assert sol.rule_report["GeneralDisorientation"]["count"] == 2


def test_general_disorientation_does_not_require_adjacency():
    rule = GeneralDisorientationRule(
        RuleConfig(mode="SOFT", weight=1, params={"max_delta_deg": 45})
    )
    coupling = CouplingRule(RuleConfig(mode="SOFT"))
    coupling_legacy = CouplingRule(
        RuleConfig(mode="SOFT", params={"impl": "legacy_adjacency"})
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


def test_general_disorientation_soft_allows_bad_pair():
    rule = GeneralDisorientationRule(
        RuleConfig(mode="SOFT", weight=1, params={"max_delta_deg": 45})
    )
    sol = _solve_case(
        [2],
        rules=[rule],
        targets=[{"0": 1, "90": 1, "+45": 0, "-45": 0}],
        fixed_grid=None,
    )
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    assert sol.rule_report["GeneralDisorientation"]["count"] > 0


def test_general_disorientation_conflicts_with_coupling_hard():
    disorient = GeneralDisorientationRule(
        RuleConfig(mode="HARD", params={"max_delta_deg": 45})
    )
    coupling = CouplingRule(RuleConfig(mode="HARD"))
    sol = _solve_case(
        [2],
        rules=[disorient, coupling],
        targets=[{"0": 0, "90": 0, "+45": 1, "-45": 1}],
        fixed_grid=None,
    )
    assert sol.status == "INFEASIBLE"


def test_general_disorientation_inband_counts_cross_band_adjacent_plies():
    rule = GeneralDisorientationRule(
        RuleConfig(mode="SOFT", weight=1, params={"max_delta_deg": 45})
    )
    grid = [
        ["0", "DROP"],
        ["0", "0"],
        ["0", "DROP"],
        ["0", "DROP"],
        ["90", "90"],
        ["90", "DROP"],
    ]
    problem = SSTProblem(
        T=[6, 2],
        targets=[
            {"0": 4, "90": 2, "+45": 0, "-45": 0},
            {"0": 1, "90": 1, "+45": 0, "-45": 0},
        ],
        rules=[rule],
        num_search_workers=1,
        random_seed=1,
    )
    sol = problem.solve(
        stage="polish",
        time_limit_s=0.2,
        fixed_grid=grid,
        adjacency_band_k=2,
        explain_infeasibility=False,
    )
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    assert sol.rule_report["GeneralDisorientation"]["count"] == 1
