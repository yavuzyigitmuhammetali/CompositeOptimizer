import pytest

from sst_cp_sat import CouplingRule, GeneralDisorientationRule, RuleConfig, SSTProblem
from sst_scoring import score_sst


pytestmark = pytest.mark.unit


def _solve_case(T, *, rules, targets, fixed_grid, band_k=None):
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
        adjacency_band_k=band_k,
        explain_infeasibility=False,
    )


def test_coupling_drop_aware_adjacency_counts_like_scorer():
    rule = CouplingRule(RuleConfig(mode="SOFT", weight=1))
    T = [4, 2]
    grid = [
        ["+45", "+45"],
        ["0", "DROP"],
        ["-45", "-45"],
        ["0", "DROP"],
    ]
    targets = [
        {"0": 2, "90": 0, "+45": 1, "-45": 1},
        {"0": 0, "90": 0, "+45": 1, "-45": 1},
    ]
    sol = _solve_case(T, rules=[rule], targets=targets, fixed_grid=grid, band_k=None)
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    metrics = score_sst(grid, T=T, band_k=None)
    assert sol.rule_report["Coupling"]["count"] == metrics.coupling_bad
    assert metrics.coupling_bad == 2


def test_coupling_inband_skips_isolated_surface_ply():
    rule = CouplingRule(RuleConfig(mode="SOFT", weight=1))
    T = [3]
    grid = [
        ["+45"],
        ["0"],
        ["0"],
    ]
    targets = [{"0": 2, "90": 0, "+45": 1, "-45": 0}]
    sol = _solve_case(T, rules=[rule], targets=targets, fixed_grid=grid, band_k=1)
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    metrics = score_sst(grid, T=T, band_k=1)
    assert metrics.coupling_bad == 1
    assert metrics.coupling_bad_inband == 0
    assert sol.rule_report["Coupling"]["count"] == metrics.coupling_bad_inband


def test_coupling_inband_counts_cross_band_adjacent_plies():
    rule = CouplingRule(RuleConfig(mode="SOFT", weight=1))
    T = [6, 2]
    grid = [
        ["-45", "DROP"],
        ["+45", "+45"],
        ["0", "DROP"],
        ["0", "DROP"],
        ["+45", "+45"],
        ["-45", "DROP"],
    ]
    targets = [
        {"0": 2, "90": 0, "+45": 2, "-45": 2},
        {"0": 0, "90": 0, "+45": 2, "-45": 0},
    ]
    sol = _solve_case(T, rules=[rule], targets=targets, fixed_grid=grid, band_k=2)
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    metrics = score_sst(grid, T=T, band_k=2)
    assert metrics.coupling_bad == 2
    assert metrics.coupling_bad_inband == 2
    assert sol.rule_report["Coupling"]["count"] == metrics.coupling_bad_inband


def test_coupling_hard_missing_opposite_adds_note():
    rule = CouplingRule(RuleConfig(mode="HARD"))
    sol = _solve_case(
        [1],
        rules=[rule],
        targets=[{"0": 0, "90": 0, "+45": 1, "-45": 0}],
        fixed_grid=None,
        band_k=None,
    )
    assert sol.status == "INFEASIBLE"
    assert "likely infeasible" in sol.notes.get("Coupling", "")


def test_coupling_disorientation_conflict_adds_note():
    rules = [
        GeneralDisorientationRule(
            RuleConfig(mode="HARD", params={"max_delta_deg": 45})
        ),
        CouplingRule(RuleConfig(mode="SOFT", weight=1)),
    ]
    sol = _solve_case(
        [3],
        rules=rules,
        targets=[{"0": 1, "90": 0, "+45": 1, "-45": 1}],
        fixed_grid=None,
        band_k=None,
    )
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    assert "forbids +45/-45 adjacency" in sol.notes.get("Coupling", "")
