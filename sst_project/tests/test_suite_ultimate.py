import pathlib
import sys

from ortools.sat.python import cp_model

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "src"))

from sst_core import SSTInputData, SSTModelBuilder  # noqa: E402
from sst_validator import SSTValidator  # noqa: E402


def solve_builder(data: SSTInputData, time_limit: float = 10.0):
    builder = SSTModelBuilder(data)
    builder.create_variables()
    builder.add_continuity_constraints()
    builder.add_user_constraints()
    builder.add_design_rules()
    builder.add_advanced_rules()
    builder.add_covering_ply_rule()
    builder.add_performance_rules()
    builder.add_drop_rules()

    if builder.cost_components:
        total_expr = cp_model.LinearExpr.Sum(
            [int(comp["weight"]) * comp["var"] for comp in builder.cost_components]  # type: ignore[index]
        )
        builder.model.Minimize(total_expr)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit
    solver.parameters.num_search_workers = 4
    status = solver.Solve(builder.model)
    grid = builder.format_solution_grid(solver) if status in (cp_model.OPTIMAL, cp_model.FEASIBLE) else []
    return status, solver, builder, grid


def test_soft_symmetry_prefers_symmetry_allows_locked_drop():
    rc = {
        "symmetry_is_hard": False,
        "symmetry_weight": 250,
        "orientation_is_hard": False,
        "grouping_is_hard": False,
        "drop_staggering_is_hard": False,
        "coupling_is_hard": False,
        "covering_is_hard": True,
    }
    data = SSTInputData(
        panel_thicknesses=[5, 4],
        fixed_cells={(1, 1): 90, (1, 2): 90},
        rules_config=rc,
    )
    status, solver, builder, grid = solve_builder(data)
    assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)

    master_angles = [solver.Value(var) for var in builder.master_angles]
    assert master_angles == list(reversed(master_angles)), "Soft symmetry weight should enforce mirrored master angles"
    assert grid[1].count("-") == 1, "Locked thinner panel should be forced to drop exactly one ply"

    validator = SSTValidator(grid)
    asym_score, _ = validator.check_weighted_asymmetry()
    assert asym_score > 0, "Physical stack should show asymmetry because of the forced single ply drop"


def test_coupling_widow_sequence_is_rejected():
    rc = {
        "symmetry_is_hard": False,
        "orientation_is_hard": False,
        "grouping_is_hard": False,
        "drop_staggering_is_hard": False,
        "coupling_is_hard": True,
        "covering_is_hard": False,
    }
    fixed_cells = {(0, idx): angle for idx, angle in enumerate([0, 45, 0, 0, 0])}
    data = SSTInputData(panel_thicknesses=[5], fixed_cells=fixed_cells, rules_config=rc)
    status, _, _, _ = solve_builder(data, time_limit=5.0)
    assert status == cp_model.INFEASIBLE, "Widowed +45 should make the model infeasible under hard coupling rule"


def test_staggered_balance_rectifies_on_next_panel():
    rc = {
        "symmetry_is_hard": False,
        "orientation_is_hard": False,
        "grouping_is_hard": False,
        "balance_is_hard": False,
        "drop_staggering_is_hard": False,
        "coupling_is_hard": False,
        "covering_is_hard": True,
    }
    targets = {
        0: {0: 4, 90: 2, 45: 7, -45: 7},  # delta 0
        1: {0: 4, 90: 2, 45: 7, -45: 5},  # delta +2
    }
    data = SSTInputData(panel_thicknesses=[20, 18, 16], target_counts=targets, rules_config=rc)
    status, solver, builder, grid = solve_builder(data, time_limit=15.0)
    assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE)

    validator = SSTValidator(grid)
    balance_diffs = validator.check_balance()
    assert balance_diffs[0][1] == 0
    assert balance_diffs[1][1] == 2
    assert balance_diffs[2][1] <= 0, "Immediate rectification should balance or flip the sign on the next panel"
    assert abs(balance_diffs[1][1]) <= 2 and abs(balance_diffs[2][1]) <= 2


if __name__ == "__main__":
    test_soft_symmetry_prefers_symmetry_allows_locked_drop()
    test_coupling_widow_sequence_is_rejected()
    test_staggered_balance_rectifies_on_next_panel()
