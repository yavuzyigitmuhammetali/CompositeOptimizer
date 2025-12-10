import pathlib
import sys
from typing import Dict, Tuple

from ortools.sat.python import cp_model

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "src"))

from sst_core import SSTInputData, SSTModelBuilder  # noqa: E402
from sst_validator import SSTValidator  # noqa: E402
from sst_visualizer import generate_excel_report  # noqa: E402


def build_targets() -> Dict[int, Dict[int, int]]:
    """Monotone decreasing counts per panel, biased to 0/45."""
    targets = {
        0: {0: 24, 90: 12, 45: 18, -45: 18},  # 72
        1: {0: 22, 90: 10, 45: 16, -45: 16},  # 64
        2: {0: 20, 90: 8, 45: 14, -45: 14},   # 56
        3: {0: 18, 90: 6, 45: 12, -45: 12},   # 48
        4: {0: 15, 90: 5, 45: 10, -45: 10},   # 40
        5: {0: 12, 90: 4, 45: 8, -45: 8},     # 32
        6: {0: 9, 90: 3, 45: 6, -45: 6},      # 24
        7: {0: 6, 90: 2, 45: 4, -45: 4},      # 16
    }
    return targets


def try_solve(attempt: int, targets: Dict[int, Dict[int, int]], soften_targets: bool, soften_rules: bool) -> Tuple[int, cp_model.CpSolver, SSTModelBuilder, list[list[str]]]:
    rc = {
        "symmetry_is_hard": True,
        "balance_is_hard": True,
        "balance_weight": 10000 if soften_rules else None,
        "orientation_is_hard": True,
        "orientation_weight": 5000 if soften_rules else None,
        "grouping_is_hard": True,
        "grouping_limit": 3,
        "external_is_hard": True,
        "distribution_is_hard": False,
        "drop_staggering_is_hard": True,
        "drop_min_spacing": 3,
        "buckling_priority": 2.0,
        "lateral_bending_priority": 0.5,
        "disorientation_is_hard": True,
        "coupling_is_hard": not soften_rules,
        "coupling_weight": 5000 if soften_rules else None,
        "targets_are_hard": not soften_targets,
        "targets_weight": 1000 if soften_targets else None,
        "covering_is_hard": True,
    }
    data = SSTInputData(
        panel_thicknesses=[72, 64, 56, 48, 40, 32, 24, 16],
        fixed_cells={},
        target_counts=targets,
        rules_config=rc,
    )
    builder = SSTModelBuilder(data)
    builder.create_variables()
    builder.add_continuity_constraints()
    builder.add_user_constraints()
    builder.add_design_rules()
    builder.add_advanced_rules()
    builder.add_covering_ply_rule()
    builder.add_performance_rules()
    builder.add_drop_rules()
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 120.0
    solver.parameters.num_search_workers = 8
    status = solver.Solve(builder.model)
    builder.last_status = status
    grid = []
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        grid = builder.format_solution_grid(solver)
    return status, solver, builder, grid


def deviation_report(grid: list[list[str]], targets: Dict[int, Dict[int, int]]) -> Dict[str, int]:
    validator = SSTValidator(grid)
    deviations: Dict[str, int] = {}
    for p_idx, angle_targets in targets.items():
        for angle_deg, target in angle_targets.items():
            actual = validator.count_angle(angle_deg, panel_idx=p_idx)
            diff = actual - target
            if diff != 0:
                deviations[f"panel{p_idx}_angle{angle_deg}"] = diff
    return deviations


def main() -> None:
    targets = build_targets()

    attempts = [
        (1, False, False, "Attempt 1: all hard"),
        (2, True, False, "Attempt 2: soften targets"),
        (3, True, True, "Attempt 3: soften targets + balance/orientation"),
    ]

    success = False
    final_status = None
    final_solver = None
    final_builder = None
    final_grid: list[list[str]] = []
    used_attempt = None
    deviations: Dict[str, int] = {}

    for num, soften_targets, soften_rules, label in attempts:
        print(f"\n=== {label} ===")
        status, solver, builder, grid = try_solve(num, targets, soften_targets, soften_rules)
        status_name = solver.StatusName(status)
        print(f"Status: {status_name}")
        if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            success = True
            final_status = status
            final_solver = solver
            final_builder = builder
            final_grid = grid
            used_attempt = num
            if soften_targets:
                deviations = deviation_report(grid, targets)
            break

    if not success:
        print("All attempts failed.")
        return

    print(f"\nSucceeded on Attempt {used_attempt}")
    if deviations:
        print("Deviations (actual - target):")
        for k, v in deviations.items():
            print(f"  {k}: {v}")
    else:
        print("No deviations from targets.")

    if final_builder and final_solver and final_grid:
        validator = SSTValidator(final_grid)
        report = {
            "Symmetry": validator.check_symmetry()[0],
            "Continuity": validator.check_continuity()[0],
            "Drop": validator.check_drop_staggering(symmetry=True)[0],
            "Disorientation": validator.check_disorientation()[0],
            "Buckling": validator.check_buckling_score()[1],
        }
        out_path = ROOT / "sst_iterative_result.xlsx"
        generate_excel_report(final_grid, final_builder.data, report, filename=str(out_path))
        print(f"Excel report written to {out_path}")
        dis_ok, _ = validator.check_disorientation()
        print(f"Disorientation check: {'OK' if dis_ok else 'FAIL'}")
        covering_ok = final_grid[-1][0] != "-"
        print(f"Covering Ply Integrity: {'PASS' if covering_ok else 'FAIL'}")


if __name__ == "__main__":
    main()
