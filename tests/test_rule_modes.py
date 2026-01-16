import pytest

from sst_cp_sat import (
    BalanceRule,
    BucklingPlacementRule,
    CouplingRule,
    DropOffPackageRule,
    DropOffUniformRule,
    ExternalPliesRule,
    InterlaminarShearRule,
    LateralBendingRule,
    MaxGroupingRule,
    OrientationPercentageRule,
    RegularDistributionRule,
    RuleConfig,
    SSTProblem,
    SymmetryRule,
)
from sst_scoring import score_sst
from tests.utils import external_plies_ok, is_balanced, is_symmetric

pytestmark = pytest.mark.unit


def _solve_case(
    T,
    *,
    rules,
    targets,
    locks=None,
    fixed_grid=None,
):
    problem = SSTProblem(
        T=T,
        targets=targets,
        locks=locks,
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


def test_symmetry_hard_and_soft():
    hard = _solve_case(
        [4],
        rules=[SymmetryRule(RuleConfig(mode="HARD"))],
        targets=[{"0": 2, "90": 2, "+45": 0, "-45": 0}],
    )
    assert hard.status in ("OPTIMAL", "FEASIBLE")
    assert is_symmetric(hard.grid)

    rule = SymmetryRule(RuleConfig(mode="SOFT", weight=2))
    soft = _solve_case(
        [4],
        rules=[rule],
        targets=[{"0": 2, "90": 2, "+45": 0, "-45": 0}],
    )
    baseline = _solve_case(
        [4],
        rules=[rule],
        fixed_grid=[["0"], ["90"], ["0"], ["+45"]],
        targets=[{"0": 2, "90": 1, "+45": 1, "-45": 0}],
    )
    assert baseline.rule_report["Symmetry"]["penalty"] > 0
    assert soft.rule_report["Symmetry"]["penalty"] < baseline.rule_report["Symmetry"]["penalty"]


def test_balance_hard_and_soft():
    hard = _solve_case(
        [4],
        rules=[BalanceRule(RuleConfig(mode="HARD"))],
        targets=[{"0": 0, "90": 0, "+45": 2, "-45": 2}],
    )
    assert hard.status in ("OPTIMAL", "FEASIBLE")
    assert is_balanced(hard.grid)

    rule = BalanceRule(RuleConfig(mode="SOFT", weight=2))
    balanced = _solve_case(
        [4],
        rules=[rule],
        targets=[{"0": 0, "90": 0, "+45": 2, "-45": 2}],
    )
    unbalanced = _solve_case(
        [4],
        rules=[rule],
        targets=[{"0": 0, "90": 0, "+45": 3, "-45": 1}],
    )
    assert balanced.rule_report["Balance"]["penalty"] == 0
    assert unbalanced.rule_report["Balance"]["penalty"] > 0


def test_orientation_percentage_hard_and_soft():
    rule_hard = OrientationPercentageRule(
        RuleConfig(mode="HARD", params={"min_pct": 0.25, "max_pct": 0.25})
    )
    hard = _solve_case(
        [4], rules=[rule_hard], targets=[{"0": 1, "90": 1, "+45": 1, "-45": 1}]
    )
    assert hard.status in ("OPTIMAL", "FEASIBLE")
    counts = {"0": 0, "90": 0, "+45": 0, "-45": 0}
    for r in range(len(hard.grid)):
        counts[hard.grid[r][0]] += 1
    assert all(value == 1 for value in counts.values())

    rule_soft = OrientationPercentageRule(
        RuleConfig(mode="SOFT", weight=1, params={"min_pct": 0.25, "max_pct": 0.25})
    )
    ok = _solve_case(
        [4], rules=[rule_soft], targets=[{"0": 1, "90": 1, "+45": 1, "-45": 1}]
    )
    bad = _solve_case(
        [4], rules=[rule_soft], targets=[{"0": 4, "90": 0, "+45": 0, "-45": 0}]
    )
    assert ok.rule_report["OrientationPercentage"]["penalty"] == 0
    assert bad.rule_report["OrientationPercentage"]["penalty"] > 0


def test_external_plies_hard_and_soft():
    hard = _solve_case(
        [4],
        rules=[ExternalPliesRule(RuleConfig(mode="HARD"))],
        targets=[{"0": 0, "90": 0, "+45": 2, "-45": 2}],
    )
    assert hard.status in ("OPTIMAL", "FEASIBLE")
    assert external_plies_ok(hard.grid)

    rule = ExternalPliesRule(RuleConfig(mode="SOFT", weight=2))
    soft = _solve_case(
        [4], rules=[rule], targets=[{"0": 1, "90": 1, "+45": 1, "-45": 1}]
    )
    baseline = _solve_case(
        [4],
        rules=[rule],
        fixed_grid=[["0"], ["+45"], ["-45"], ["90"]],
        targets=[{"0": 1, "90": 1, "+45": 1, "-45": 1}],
    )
    assert baseline.rule_report["ExternalPlies"]["penalty"] > 0
    assert soft.rule_report["ExternalPlies"]["penalty"] < baseline.rule_report["ExternalPlies"]["penalty"]


def test_external_plies_two_surface_layers_hard():
    rule = ExternalPliesRule(
        RuleConfig(mode="HARD", params={"n_surface_plies": 2})
    )
    sol = _solve_case(
        [4],
        rules=[rule],
        targets=[{"0": 1, "90": 1, "+45": 1, "-45": 1}],
    )
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    assert sol.grid[0][0] in ("+45", "-45")
    assert sol.grid[1][0] in ("+45", "-45")


def test_external_plies_both_surfaces_hard():
    rule = ExternalPliesRule(
        RuleConfig(mode="HARD", params={"both_surfaces": True})
    )
    sol = _solve_case(
        [4],
        rules=[rule],
        targets=[{"0": 1, "90": 1, "+45": 1, "-45": 1}],
    )
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    assert sol.grid[0][0] in ("+45", "-45")
    assert sol.grid[3][0] in ("+45", "-45")


def test_interlaminar_hard_and_soft():
    rule_hard = InterlaminarShearRule(RuleConfig(mode="HARD"))
    hard = _solve_case(
        [4],
        rules=[rule_hard],
        targets=[{"0": 1, "90": 1, "+45": 1, "-45": 1}],
    )
    assert hard.status in ("OPTIMAL", "FEASIBLE")
    metrics_hard = score_sst(hard.grid, band_k=None)
    assert metrics_hard.total_0_90 == 0

    rule_soft = InterlaminarShearRule(RuleConfig(mode="SOFT", weight=2))
    soft = _solve_case(
        [4],
        rules=[rule_soft],
        targets=[{"0": 1, "90": 1, "+45": 1, "-45": 1}],
    )
    baseline = _solve_case(
        [4],
        rules=[rule_soft],
        targets=[{"0": 1, "90": 1, "+45": 1, "-45": 1}],
        fixed_grid=[["0"], ["90"], ["+45"], ["-45"]],
    )
    assert baseline.rule_report["InterlaminarShear"]["penalty"] > 0
    assert soft.rule_report["InterlaminarShear"]["penalty"] < baseline.rule_report["InterlaminarShear"]["penalty"]


def test_interlaminar_strict_counts_pm45_adjacency():
    rule_strict = InterlaminarShearRule(
        RuleConfig(mode="SOFT", weight=1, params={"variant": "DELTA_45"})
    )
    sol = _solve_case(
        [2],
        rules=[rule_strict],
        targets=[{"0": 0, "90": 0, "+45": 1, "-45": 1}],
        fixed_grid=[["+45"], ["-45"]],
    )
    assert sol.rule_report["InterlaminarShear"]["count"] == 1


def test_disorientation_strict_conflicts_with_coupling():
    rules = [
        InterlaminarShearRule(
            RuleConfig(mode="HARD", params={"variant": "DELTA_45"})
        ),
        CouplingRule(RuleConfig(mode="SOFT", weight=2)),
    ]
    sol = _solve_case(
        [4],
        rules=rules,
        targets=[{"0": 1, "90": 1, "+45": 1, "-45": 1}],
    )
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    assert sol.rule_report["InterlaminarShear"]["count"] == 0
    assert sol.rule_report["Coupling"]["penalty"] > 0


def test_coupling_soft_penalty_minimized():
    rule = CouplingRule(RuleConfig(mode="SOFT", weight=2))
    soft = _solve_case(
        [4],
        rules=[rule],
        targets=[{"0": 1, "90": 1, "+45": 1, "-45": 1}],
    )
    baseline = _solve_case(
        [4],
        rules=[rule],
        targets=[{"0": 1, "90": 1, "+45": 1, "-45": 1}],
        fixed_grid=[["+45"], ["0"], ["90"], ["-45"]],
    )
    assert baseline.rule_report["Coupling"]["penalty"] > 0
    assert soft.rule_report["Coupling"]["penalty"] < baseline.rule_report["Coupling"]["penalty"]


def test_regular_distribution_soft_penalty_minimized():
    rule = RegularDistributionRule(RuleConfig(mode="SOFT", weight=1))
    soft = _solve_case(
        [4],
        rules=[rule],
        targets=[{"0": 2, "90": 2}],
    )
    baseline = _solve_case(
        [4],
        rules=[rule],
        targets=[{"0": 2, "90": 2}],
        fixed_grid=[["0"], ["0"], ["90"], ["90"]],
    )
    assert baseline.rule_report["RegularDistribution"]["penalty"] > 0
    assert soft.rule_report["RegularDistribution"]["penalty"] < baseline.rule_report["RegularDistribution"]["penalty"]


def test_dropoff_uniform_soft_penalty_minimized():
    rule = DropOffUniformRule(
        RuleConfig(mode="SOFT", weight=1, params={"window": 3, "k": 1})
    )
    soft = _solve_case(
        [4, 2],
        rules=[rule],
        targets=[
            {"0": 4, "90": 0, "+45": 0, "-45": 0},
            {"0": 2, "90": 0, "+45": 0, "-45": 0},
        ],
    )
    baseline = _solve_case(
        [4, 2],
        rules=[rule],
        fixed_grid=[
            ["0", "0"],
            ["0", "0"],
            ["0", "DROP"],
            ["0", "DROP"],
        ],
        targets=[
            {"0": 4, "90": 0, "+45": 0, "-45": 0},
            {"0": 2, "90": 0, "+45": 0, "-45": 0},
        ],
    )
    assert baseline.rule_report["DropOffUniform"]["penalty"] > 0
    assert soft.rule_report["DropOffUniform"]["penalty"] < baseline.rule_report["DropOffUniform"]["penalty"]


def test_dropoff_package_soft_penalty_minimized():
    rule = DropOffPackageRule(
        RuleConfig(mode="SOFT", weight=1, params={"window": 2, "k": 1})
    )
    targets = [
        {"0": 6, "90": 0, "+45": 0, "-45": 0},
        {"0": 4, "90": 0, "+45": 0, "-45": 0},
        {"0": 2, "90": 0, "+45": 0, "-45": 0},
    ]
    soft = _solve_case(
        [6, 4, 2],
        rules=[rule],
        targets=targets,
    )
    baseline = _solve_case(
        [6, 4, 2],
        rules=[rule],
        fixed_grid=[
            ["0", "0", "0"],
            ["0", "0", "0"],
            ["0", "0", "DROP"],
            ["0", "0", "DROP"],
            ["0", "DROP", "DROP"],
            ["0", "DROP", "DROP"],
        ],
        targets=targets,
    )
    assert baseline.rule_report["DropOffPackage"]["penalty"] > 0
    assert soft.rule_report["DropOffPackage"]["penalty"] < baseline.rule_report["DropOffPackage"]["penalty"]


def test_buckling_placement_prefers_pm45_surfaces():
    rule = BucklingPlacementRule(RuleConfig(mode="SOFT", weight=5))
    sol = _solve_case(
        [4],
        rules=[rule],
        targets=[{"0": 2, "90": 0, "+45": 1, "-45": 1}],
    )
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    assert sol.grid[0][0] in ("+45", "-45")
    assert sol.grid[3][0] in ("+45", "-45")
    assert sol.grid[1][0] == "0"
    assert sol.grid[2][0] == "0"


def test_lateral_bending_prefers_90_surfaces():
    rule = LateralBendingRule(RuleConfig(mode="SOFT", weight=5))
    sol = _solve_case(
        [4],
        rules=[rule],
        targets=[{"0": 2, "90": 2, "+45": 0, "-45": 0}],
    )
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    assert sol.grid[0][0] == "90"
    assert sol.grid[3][0] == "90"
    assert sol.grid[1][0] == "0"
    assert sol.grid[2][0] == "0"


def test_same_angle_adjacency_soft_penalty_minimized():
    from sst_cp_sat import SameAngleAdjacencyRule

    rule = SameAngleAdjacencyRule(RuleConfig(mode="SOFT", weight=2))
    soft = _solve_case(
        [4],
        rules=[rule],
        targets=[{"0": 2, "90": 2}],
    )
    baseline = _solve_case(
        [4],
        rules=[rule],
        targets=[{"0": 2, "90": 2}],
        fixed_grid=[["0"], ["0"], ["90"], ["90"]],
    )
    assert baseline.rule_report["SameAngleAdjacency"]["penalty"] > 0
    assert soft.rule_report["SameAngleAdjacency"]["penalty"] < baseline.rule_report["SameAngleAdjacency"]["penalty"]


def test_max_grouping_soft_enforced_as_hard():
    rule = MaxGroupingRule(RuleConfig(mode="SOFT", params={"max_group": 2}))
    sol = _solve_case(
        [3],
        rules=[rule],
        targets=[{"0": 3, "90": 0, "+45": 0, "-45": 0}],
        locks={(0, 0): "0", (1, 0): "0", (2, 0): "0"},
    )
    assert sol.status == "INFEASIBLE"
