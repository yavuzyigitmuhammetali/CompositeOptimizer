import pytest
from ortools.sat.python import cp_model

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
from sst.model.types import ANGLE_INDEX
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
    assert (
        soft.rule_report["Symmetry"]["penalty"]
        < baseline.rule_report["Symmetry"]["penalty"]
    )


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
        RuleConfig(mode="HARD", params={"min_pct": 0.08, "max_pct": 0.67})
    )
    hard = _solve_case(
        [12], rules=[rule_hard], targets=[{"0": 2, "90": 2, "+45": 8, "-45": 0}]
    )
    assert hard.status in ("OPTIMAL", "FEASIBLE")
    counts = {"0": 0, "90": 0, "+45": 0, "-45": 0}
    for r in range(len(hard.grid)):
        counts[hard.grid[r][0]] += 1
    assert counts["-45"] == 0

    rule_soft = OrientationPercentageRule(
        RuleConfig(mode="SOFT", weight=1, params={"min_pct": 0.08, "max_pct": 0.67})
    )
    ok = _solve_case(
        [12], rules=[rule_soft], targets=[{"0": 2, "90": 2, "+45": 8, "-45": 0}]
    )
    bad = _solve_case(
        [12], rules=[rule_soft], targets=[{"0": 12, "90": 0, "+45": 0, "-45": 0}]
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
    assert (
        soft.rule_report["ExternalPlies"]["penalty"]
        < baseline.rule_report["ExternalPlies"]["penalty"]
    )


def test_external_plies_two_surface_layers_hard():
    rule = ExternalPliesRule(RuleConfig(mode="HARD", params={"n_surface_plies": 2}))
    sol = _solve_case(
        [4],
        rules=[rule],
        targets=[{"0": 0, "90": 0, "+45": 2, "-45": 2}],
    )
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    assert external_plies_ok(sol.grid)


def test_external_plies_both_surfaces_hard():
    rule = ExternalPliesRule(RuleConfig(mode="HARD", params={"both_surfaces": True}))
    sol = _solve_case(
        [4],
        rules=[rule],
        targets=[{"0": 0, "90": 0, "+45": 2, "-45": 2}],
    )
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    assert external_plies_ok(sol.grid, both_surfaces=True)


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
    assert (
        soft.rule_report["InterlaminarShear"]["penalty"]
        < baseline.rule_report["InterlaminarShear"]["penalty"]
    )


def test_interlaminar_variant_allows_pm45_adjacency():
    rule = InterlaminarShearRule(
        RuleConfig(mode="SOFT", weight=1, params={"variant": "DELTA_45"})
    )
    sol = _solve_case(
        [2],
        rules=[rule],
        targets=[{"0": 0, "90": 0, "+45": 1, "-45": 1}],
        fixed_grid=[["+45"], ["-45"]],
    )
    assert sol.rule_report["InterlaminarShear"]["count"] == 0


def test_interlaminar_allows_pm45_with_coupling():
    rules = [
        InterlaminarShearRule(RuleConfig(mode="HARD")),
        CouplingRule(RuleConfig(mode="SOFT", weight=2)),
    ]
    sol = _solve_case(
        [2],
        rules=rules,
        targets=[{"0": 0, "90": 0, "+45": 1, "-45": 1}],
        fixed_grid=[["+45"], ["-45"]],
    )
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    assert sol.rule_report["InterlaminarShear"]["count"] == 0
    assert sol.rule_report["Coupling"]["penalty"] == 0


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
    assert (
        soft.rule_report["Coupling"]["penalty"]
        < baseline.rule_report["Coupling"]["penalty"]
    )
    metrics = score_sst(soft.grid, band_k=None)
    assert metrics.coupling_bad <= score_sst(baseline.grid, band_k=None).coupling_bad
    assert metrics.coupling_bad == soft.rule_report["Coupling"]["count"]


def test_coupling_hard_pairs_pm45():
    rule = CouplingRule(RuleConfig(mode="HARD"))
    sol = _solve_case(
        [6],
        rules=[rule],
        targets=[{"0": 2, "90": 2, "+45": 1, "-45": 1}],
    )
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    metrics = score_sst(sol.grid, band_k=None)
    assert metrics.coupling_bad == 0


def test_coupling_hard_infeasible_unpaired_pm45():
    rule = CouplingRule(RuleConfig(mode="HARD"))
    sol = _solve_case(
        [1],
        rules=[rule],
        targets=[{"0": 0, "90": 0, "+45": 1, "-45": 0}],
    )
    assert sol.status == "INFEASIBLE"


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
    assert (
        soft.rule_report["RegularDistribution"]["penalty"]
        < baseline.rule_report["RegularDistribution"]["penalty"]
    )


def test_regular_distribution_hard_downgrades_to_soft():
    rule = RegularDistributionRule(RuleConfig(mode="HARD", weight=1))
    sol = _solve_case(
        [4],
        rules=[rule],
        targets=[{"0": 2, "90": 2}],
        fixed_grid=[["0"], ["0"], ["90"], ["90"]],
    )
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    assert sol.rule_report["RegularDistribution"]["penalty"] > 0
    assert "HARD not supported" in sol.notes.get("RegularDistribution", "")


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
    assert (
        soft.rule_report["DropOffUniform"]["penalty"]
        < baseline.rule_report["DropOffUniform"]["penalty"]
    )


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
    assert (
        soft.rule_report["DropOffPackage"]["penalty"]
        < baseline.rule_report["DropOffPackage"]["penalty"]
    )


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


def test_buckling_placement_distance_power_prefers_outer():
    def avg_pm45_dist(grid):
        if not grid:
            return 0.0
        R = len(grid)
        P = len(grid[0])
        dists = []
        for r in range(R):
            dist = min(r, R - 1 - r)
            for p in range(P):
                if grid[r][p] in ("+45", "-45"):
                    dists.append(dist)
        if not dists:
            return 0.0
        return sum(dists) / len(dists)

    targets = [{"0": 2, "90": 0, "+45": 3, "-45": 3}]
    rule_p1 = BucklingPlacementRule(
        RuleConfig(
            mode="SOFT",
            weight=5,
            params={"distance_power": 1, "ignore_first_n_surface": 1},
        )
    )
    rule_p2 = BucklingPlacementRule(
        RuleConfig(
            mode="SOFT",
            weight=5,
            params={"distance_power": 2, "ignore_first_n_surface": 1},
        )
    )
    sol_p1 = _solve_case([8], rules=[rule_p1], targets=targets)
    sol_p2 = _solve_case([8], rules=[rule_p2], targets=targets)
    assert sol_p1.status in ("OPTIMAL", "FEASIBLE")
    assert sol_p2.status in ("OPTIMAL", "FEASIBLE")
    assert avg_pm45_dist(sol_p2.grid) <= avg_pm45_dist(sol_p1.grid)
    assert (
        sol_p1.rule_report["BucklingPlacement"]["penalty"]
        != sol_p2.rule_report["BucklingPlacement"]["penalty"]
    )


def test_buckling_placement_row_map_aggregates_weights():
    model = cp_model.CpModel()
    row_map = [0, 1, 2, 2, 1, 0]
    r_model = 3
    p_count = 1
    cell_is = []
    for r in range(r_model):
        row = []
        for p in range(p_count):
            row.append([model.NewBoolVar(f"cell_{r}_{p}_{a}") for a in range(4)])
        cell_is.append(row)
    rule = BucklingPlacementRule(
        RuleConfig(
            mode="SOFT",
            weight=1,
            params={"distance_power": 1, "ignore_first_n_surface": 0},
        )
    )
    penalties = rule.add_soft(
        model,
        {"cell_is": cell_is},
        {"R_full": 6, "R": r_model, "row_map_full_to_model": row_map, "P": p_count},
    )
    weights = {}
    for var, weight in penalties:
        key = var.Index()
        weights.setdefault(key, 0)
        weights[key] += weight
    assert len(penalties) == len(weights)
    idx_plus = ANGLE_INDEX["+45"]
    idx_minus = ANGLE_INDEX["-45"]
    assert weights[cell_is[0][0][idx_plus].Index()] == 2
    assert weights[cell_is[1][0][idx_plus].Index()] == 4
    assert weights[cell_is[2][0][idx_plus].Index()] == 6
    assert weights[cell_is[0][0][idx_minus].Index()] == 2
    assert weights[cell_is[1][0][idx_minus].Index()] == 4
    assert weights[cell_is[2][0][idx_minus].Index()] == 6


def test_buckling_placement_ignore_first_surface():
    fixed_grid = [["+45"], ["0"], ["0"], ["-45"]]
    targets = [{"0": 2, "90": 0, "+45": 1, "-45": 1}]
    rule_all = BucklingPlacementRule(
        RuleConfig(
            mode="SOFT",
            weight=5,
            params={"distance_power": 1},
        )
    )
    rule_ignore = BucklingPlacementRule(
        RuleConfig(
            mode="SOFT",
            weight=5,
            params={"distance_power": 1, "ignore_first_n_surface": 1},
        )
    )
    sol_all = _solve_case([4], rules=[rule_all], targets=targets, fixed_grid=fixed_grid)
    sol_ignore = _solve_case(
        [4], rules=[rule_ignore], targets=targets, fixed_grid=fixed_grid
    )
    assert sol_all.status in ("OPTIMAL", "FEASIBLE")
    assert sol_ignore.status in ("OPTIMAL", "FEASIBLE")
    assert sol_all.rule_report["BucklingPlacement"]["penalty"] > 0
    assert sol_ignore.rule_report["BucklingPlacement"]["penalty"] == 0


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


def test_lateral_bending_surface_angles_param_prefers_0_surfaces():
    rule = LateralBendingRule(
        RuleConfig(mode="SOFT", weight=5, params={"surface_angles": ["0"]})
    )
    sol = _solve_case(
        [4],
        rules=[rule],
        targets=[{"0": 2, "90": 2, "+45": 0, "-45": 0}],
    )
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    assert sol.grid[0][0] == "0"
    assert sol.grid[3][0] == "0"
    assert sol.grid[1][0] == "90"
    assert sol.grid[2][0] == "90"


def test_lateral_bending_hard_downgrades_to_soft():
    rule = LateralBendingRule(RuleConfig(mode="HARD", weight=5))
    sol = _solve_case(
        [4],
        rules=[rule],
        targets=[{"0": 3, "90": 1}],
        fixed_grid=[["0"], ["90"], ["0"], ["0"]],
    )
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    assert sol.rule_report["LateralBending"]["penalty"] > 0
    assert "HARD not supported" in sol.notes.get("LateralBending", "")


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
    assert (
        soft.rule_report["SameAngleAdjacency"]["penalty"]
        < baseline.rule_report["SameAngleAdjacency"]["penalty"]
    )


def test_same_angle_adjacency_hard_downgrades_to_soft():
    from sst_cp_sat import SameAngleAdjacencyRule

    rule = SameAngleAdjacencyRule(RuleConfig(mode="HARD", weight=2))
    sol = _solve_case(
        [4],
        rules=[rule],
        targets=[{"0": 2, "90": 2}],
        fixed_grid=[["0"], ["0"], ["90"], ["90"]],
    )
    assert sol.status in ("OPTIMAL", "FEASIBLE")
    assert sol.rule_report["SameAngleAdjacency"]["penalty"] > 0
    assert "HARD not supported" in sol.notes.get("SameAngleAdjacency", "")


def test_max_grouping_soft_enforced_as_hard():
    rule = MaxGroupingRule(RuleConfig(mode="SOFT", params={"max_group": 2}))
    sol = _solve_case(
        [3],
        rules=[rule],
        targets=[{"0": 3, "90": 0, "+45": 0, "-45": 0}],
        locks={(0, 0): "0", (1, 0): "0", (2, 0): "0"},
    )
    assert sol.status == "INFEASIBLE"
