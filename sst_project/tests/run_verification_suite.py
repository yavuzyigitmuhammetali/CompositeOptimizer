import pathlib
import sys
from typing import Dict, Tuple

from ortools.sat.python import cp_model

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "src"))

from sst_core import SSTInputData, SSTModelBuilder  # noqa: E402
from sst_validator import SSTValidator  # noqa: E402
from sst_visualizer import generate_excel_report  # noqa: E402


def run_builder(data: SSTInputData, time_limit: float = 60.0) -> Tuple[cp_model.CpSolver, SSTModelBuilder, list[list[str]]]:
    builder = SSTModelBuilder(data)
    builder.create_variables()
    builder.add_continuity_constraints()
    builder.add_user_constraints()
    builder.add_design_rules()
    builder.add_advanced_rules()
    builder.add_drop_rules()
    solver, grid = builder.solve(time_limit=time_limit)
    return solver, builder, grid


def validator_report(validator: SSTValidator, grouping_limit: int) -> Dict[str, object]:
    sym_ok, _ = validator.check_symmetry()
    cont_ok, cont_viol = validator.check_continuity()
    grp_ok, grp_viol = validator.check_grouping(limit=grouping_limit)
    drop_ok, drop_viol = validator.check_drop_staggering(symmetry=True)
    dis_ok, dis_viol = validator.check_disorientation()
    buck_raw, buck_norm = validator.check_buckling_score()
    return {
        "Symmetry": "OK" if sym_ok else "FAIL",
        "Continuity issues": len(cont_viol),
        "Grouping issues": len(grp_viol),
        "Drop staggering issues": len(drop_viol),
        "Disorientation": "OK" if dis_ok else f"FAIL ({len(dis_viol)})",
        "Buckling Score": f"{buck_raw} (norm={buck_norm:.3f})",
    }


def write_excel(grid: list[list[str]], data: SSTInputData, name: str) -> None:
    validator = SSTValidator(grid)
    grouping_limit = int(data.rules_config.get("grouping_limit", 3))
    report = validator_report(validator, grouping_limit)
    out_path = ROOT / name
    generate_excel_report(grid, data, report, filename=str(out_path))


def test_fixed_cells() -> bool:
    data = SSTInputData(
        panel_thicknesses=[10, 10, 10],
        fixed_cells={
            (0, 0): 45,
            (1, 5): 90,
            (2, 9): 0,
        },
        target_counts={},
        rules_config={
            "symmetry_is_hard": False,
            "orientation_is_hard": False,
            "grouping_is_hard": True,
            "grouping_limit": 3,
        },
    )
    solver, builder, grid = run_builder(data)
    if builder.last_status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return False
    write_excel(grid, data, "sst_verif_test1_fixed.xlsx")
    conditions = [
        grid[0][0] == "45",
        grid[1][5] == "90",
        grid[2][9] == "0",
        all(val != "-" for row in grid for val in row),
    ]
    return all(conditions)


def test_targets() -> bool:
    data = SSTInputData(
        panel_thicknesses=[20],
        fixed_cells={},
        target_counts={0: {0: 10, 90: 10}},
        rules_config={
            "orientation_is_hard": False,
            "balance_is_hard": False,
            "symmetry_is_hard": False,
            "grouping_is_hard": True,
            "grouping_limit": 3,
        },
    )
    solver, builder, grid = run_builder(data)
    if builder.last_status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return False
    validator = SSTValidator(grid)
    zeros = validator.count_angle(0)
    nineties = validator.count_angle(90)
    write_excel(grid, data, "sst_verif_test2_targets.xlsx")
    return zeros == 10 and nineties == 10


def test_soft_resilience() -> Tuple[bool, float]:
    fixed = {(0, idx): 0 for idx in range(8)}
    data = SSTInputData(
        panel_thicknesses=[10],
        fixed_cells=fixed,
        target_counts={},
        rules_config={
            "orientation_is_hard": False,
            "orientation_weight": 100,
            "balance_is_hard": False,
            "balance_weight": 100,
            "symmetry_is_hard": False,
            "grouping_is_hard": False,
        },
    )
    solver, builder, grid = run_builder(data)
    if builder.last_status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return False, 0.0
    objective = solver.ObjectiveValue()
    fixed_ok = all(grid[0][idx] == "0" for idx in range(8))
    write_excel(grid, data, "sst_verif_test3_soft.xlsx")
    return objective > 0 and fixed_ok, objective


def test_monster() -> Tuple[bool, float]:
    data = SSTInputData(
        panel_thicknesses=[72, 64, 56, 48, 40, 32, 24, 16],
        fixed_cells={},
        target_counts={},
        rules_config={
            "symmetry_is_hard": True,
            "balance_is_hard": True,
            "grouping_is_hard": True,
            "grouping_limit": 3,
            "orientation_is_hard": False,
            "external_is_hard": True,
            "distribution_is_hard": False,
            "drop_staggering_is_hard": True,
            "buckling_priority": 2.0,
            "lateral_bending_priority": 0.5,
            "disorientation_is_hard": True,
            "coupling_is_hard": True,
        },
    )
    solver, builder, grid = run_builder(data, time_limit=90.0)
    if builder.last_status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return False, solver.WallTime()
    validator = SSTValidator(grid)
    sym_ok, _ = validator.check_symmetry()
    cont_ok, _ = validator.check_continuity()
    drop_ok, _ = validator.check_drop_staggering(symmetry=True)
    buck_raw, buck_norm = validator.check_buckling_score()
    buckling_high = buck_norm >= 0.95
    all_ok = sym_ok and cont_ok and drop_ok and buckling_high
    write_excel(grid, data, "sst_verif_test4_monster.xlsx")
    return all_ok, solver.WallTime()


def main() -> None:
    results: Dict[str, str] = {}

    # Test 1
    res1 = test_fixed_cells()
    results["Test 1 (Fixed Cells)"] = "PASS" if res1 else "FAIL"

    # Test 2
    res2 = test_targets()
    results["Test 2 (Targets)"] = "PASS" if res2 else "FAIL"

    # Test 3
    res3, penalty = test_soft_resilience()
    results["Test 3 (Soft Resilience)"] = f"{'PASS' if res3 else 'FAIL'} (Penalty: {penalty})"

    # Test 4
    res4, elapsed = test_monster()
    results["Test 4 (Monster 72-Ply)"] = f"{'PASS' if res4 else 'FAIL'} (Time: {elapsed:.2f} sec)"

    for k in ["Test 1 (Fixed Cells)", "Test 2 (Targets)", "Test 3 (Soft Resilience)", "Test 4 (Monster 72-Ply)"]:
        print(f"{k}: {results[k]}")


if __name__ == "__main__":
    main()
