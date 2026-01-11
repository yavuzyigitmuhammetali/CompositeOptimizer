import pathlib
import sys
from typing import Dict, Tuple

from ortools.sat.python import cp_model

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "src"))

from sst_core import SSTInputData, SSTModelBuilder  # noqa: E402
from sst_validator import SSTValidator  # noqa: E402


def solve_case(data: SSTInputData, time_limit: float = 10.0) -> Tuple[cp_model.CpSolver, SSTModelBuilder, list[list[str]]]:
    builder = SSTModelBuilder(data)
    builder.create_variables()
    builder.add_continuity_constraints()
    builder.add_user_constraints()
    builder.add_design_rules()
    builder.add_advanced_rules()
    builder.add_drop_rules()
    solver, grid = builder.solve(time_limit=time_limit, num_workers=1)
    return solver, builder, grid


def test_dynamic_weighting_emphasizes_thin_panel() -> None:
    rc: Dict[str, object] = {
        "orientation_is_hard": False,
        "grouping_is_hard": False,
        "grouping_limit": 0,
        "grouping_weight": 1,
        "drop_staggering_is_hard": False,
        "covering_is_hard": True,
        "dynamic_weighting": True,
        "surface_block_size": 1,
    }
    fixed_cells = {(0, idx): 0 for idx in range(4)}
    data = SSTInputData(panel_thicknesses=[4, 2], fixed_cells=fixed_cells, rules_config=rc)

    solver, builder, grid = solve_case(data, time_limit=5.0)
    assert builder.last_status in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    assert grid, "Solver should return a stacking table"

    grouping_penalty_by_panel = {0: 0, 1: 0}
    for comp in builder.cost_components:
        if comp["category"] != "grouping":
            continue
        panel_idx = comp.get("panel")
        if panel_idx is None:
            continue
        grouping_penalty_by_panel[panel_idx] += int(comp["weight"]) * solver.Value(comp["var"])

    assert grouping_penalty_by_panel[0] == 4  # four windows * weight 1
    assert grouping_penalty_by_panel[1] == 16  # two windows * scaled weight 8
    assert grouping_penalty_by_panel[1] > grouping_penalty_by_panel[0]


def test_conflict_core_highlights_symmetry_and_targets(capsys) -> None:
    rc: Dict[str, object] = {
        "symmetry_is_hard": True,
        "orientation_is_hard": False,
        "grouping_is_hard": False,
        "drop_staggering_is_hard": False,
        "covering_is_hard": True,
    }
    targets = {0: {0: 1, 45: 1, -45: 2, 90: 2}}
    # Locking a skin ply to 0° forces its mirrored skin ply to 0° under hard (zonal) symmetry,
    # making the 0° target count of 1 infeasible.
    fixed_cells = {(0, 0): 0}
    data = SSTInputData(panel_thicknesses=[6], target_counts=targets, fixed_cells=fixed_cells, rules_config=rc)

    builder = SSTModelBuilder(data)
    builder.create_variables()
    builder.add_continuity_constraints()
    builder.add_user_constraints()
    builder.add_design_rules()
    solver, _ = builder.solve(time_limit=3.0, num_workers=1)

    captured = capsys.readouterr().out
    assert builder.last_status == cp_model.INFEASIBLE
    assert "Conflict detected between" in captured
    assert "Symmetry Rule" in captured
    assert "Target Rule" in captured
    assert "User Lock" in captured
    assert solver is not None


def test_surface_block_forces_internal_drops() -> None:
    base_rc: Dict[str, object] = {
        "symmetry_is_hard": False,
        "orientation_is_hard": False,
        "grouping_is_hard": False,
        "drop_staggering_is_hard": False,
        "covering_is_hard": True,
        "targets_are_hard": False,
        "targets_weight": 25,
    }
    targets = {1: {90: 2, 45: 1, -45: 1}}
    master_angles = [90, 90, 45, -45, 90, 90]
    fixed_cells = {(0, idx): angle for idx, angle in enumerate(master_angles)}

    def solve_with_block(size: int) -> Tuple[cp_model.CpSolver, SSTModelBuilder, list[list[str]]]:
        rc = dict(base_rc)
        rc["surface_block_size"] = size
        data = SSTInputData(panel_thicknesses=[6, 4], fixed_cells=fixed_cells, target_counts=targets, rules_config=rc)
        return solve_case(data, time_limit=5.0)

    solver_free, builder_free, grid_free = solve_with_block(1)
    solver_block, builder_block, grid_block = solve_with_block(2)

    assert builder_free.last_status in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    assert builder_block.last_status in (cp_model.OPTIMAL, cp_model.FEASIBLE)

    thin_panel_free = grid_free[1]
    thin_panel_blocked = grid_block[1]

    assert thin_panel_free[1] == "-" and thin_panel_free[4] == "-", "Without surface block the solver drops near the surfaces"
    assert thin_panel_blocked[2] == "-" and thin_panel_blocked[3] == "-", "Surface block forces internal drops"
    assert thin_panel_blocked[0] != "-" and thin_panel_blocked[1] != "-" and thin_panel_blocked[4] != "-" and thin_panel_blocked[5] != "-"

    validator = SSTValidator(grid_block)
    surface_ok, violations = validator.check_surface_block(2)
    assert surface_ok and not violations

    def target_penalty(builder: SSTModelBuilder, solver: cp_model.CpSolver) -> int:
        return sum(
            int(comp["weight"]) * solver.Value(comp["var"])
            for comp in builder.cost_components
            if comp["category"] == "targets"
        )

    assert target_penalty(builder_free, solver_free) == 0
    assert target_penalty(builder_block, solver_block) > 0


if __name__ == "__main__":
    test_dynamic_weighting_emphasizes_thin_panel()
    # The conflict test uses capsys when run via pytest; skip in __main__.
    test_surface_block_forces_internal_drops()
