import pathlib
import sys
from typing import Dict, List

from ortools.sat.python import cp_model

# Setup path to import from src
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "src"))

from sst_core import SSTInputData, SSTModelBuilder  # noqa: E402
from sst_validator import SSTValidator  # noqa: E402
from sst_visualizer import generate_excel_report  # noqa: E402


def run_gold_standard_demo() -> None:
    print("\n" + "=" * 60)
    print("   BOEING GOLD STANDARD SST DEMO - v6.0")
    print("   Features: Surface Block, Drop Balance, Dynamic Weighting")
    print("=" * 60 + "\n")

    # 1. SCENARIO DEFINITION: Wing Skin Panel Tapering
    thicknesses: List[int] = [60, 52, 44, 36, 28, 20]

    # Target: Enforce specific stiffness on the thinnest panel (Panel 5)
    # Use even counts to remain compatible with hard symmetry.
    targets: Dict[int, Dict[int, int]] = {
        5: {0: 8, 90: 4, 45: 4, -45: 4}
    }

    # "GOLD STANDARD" RULES CONFIGURATION
    rules_config: Dict[str, object] = {
        # --- Core Rules ---
        "symmetry_is_hard": True,
        "balance_is_hard": False,
        "balance_weight": 5000,
        "orientation_is_hard": True,
        "disorientation_is_hard": True,
        "external_is_hard": True,
        # --- Advanced Features (The "Gold" Standard) ---
        "covering_is_hard": True,
        "surface_block_size": 2,
        "drop_staggering_is_hard": False,
        "drop_balance_weight": 2500,
        "dynamic_weighting": True,
        "grouping_is_hard": True,
        "grouping_limit": 3,
        "grouping_weight": 1000,
        "distribution_is_hard": False,
        "distribution_d_max": 4,
        "distribution_weight": 5000,
        "buckling_priority": 1.0,
        "lateral_bending_priority": 1.0,
    }

    print(f"Panel Thicknesses: {thicknesses}")
    print("Constraints: Surface Block=2 (Top/Bottom), Dynamic Weighting=ON, Drop Balance=ON")

    # 2. BUILD MODEL
    data = SSTInputData(
        panel_thicknesses=thicknesses,
        target_counts=targets,
        rules_config=rules_config,
    )

    builder = SSTModelBuilder(data)
    builder.create_variables()

    # Add all constraints
    builder.add_continuity_constraints()
    builder.add_user_constraints()
    builder.add_design_rules()
    builder.add_advanced_rules()
    builder.add_covering_ply_rule()
    builder.add_performance_rules()
    builder.add_drop_rules()

    # 3. SOLVE
    print("\nSolving with CP-SAT (Advanced Mode)...")
    solver, grid = builder.solve(time_limit=45.0, num_workers=8)

    status = builder.last_status
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        print("!!! Solution Infeasible !!!")
        if builder.assumption_vars:
            print("Check conflict analysis output above.")
        return

    # 4. VALIDATION REPORT
    print("\n" + "-" * 30)
    print("VALIDATION REPORT")
    print("-" * 30)
    validator = SSTValidator(grid)

    sym_ok, _ = validator.check_symmetry()
    print(f"Symmetry: {'OK' if sym_ok else 'FAIL'}")

    cont_ok, _ = validator.check_continuity()
    print(f"Continuity: {'OK' if cont_ok else 'FAIL'}")

    surf_ok, surf_viol = validator.check_surface_block(size=2)
    print(f"Surface Block (size=2): {'OK' if surf_ok else f'FAIL ({len(surf_viol)} violations)'}")

    drop_bal_ok, drop_moments, _ = validator.check_drop_balance()
    max_moment = max([abs(m) for m in drop_moments]) if drop_moments else 0.0
    print(f"Drop Balance: {'OK' if drop_bal_ok else 'WARNING'} (Max Dipole Moment: {max_moment:.4f})")

    # 5. GENERATE EXCEL
    excel_filename = "sst_gold_standard_demo.xlsx"
    out_path = ROOT / excel_filename

    report_data = {
        "Symmetry": "OK" if sym_ok else "FAIL",
        "Surface Block (2)": "OK" if surf_ok else "FAIL",
        "Drop Balance Max Moment": f"{max_moment:.4f}",
        "Dynamic Weighting": "Active",
        "Status": solver.StatusName(status),
    }

    generated_path = generate_excel_report(grid, data, report_data, filename=str(out_path))
    print(f"\n✅ Excel report generated successfully: {generated_path}")

    # 6. VISUAL PREVIEW (Console)
    print("\nVisual Snippet (Top 6 Plies across all panels):")
    header = "      " + " ".join([f"P{i}".ljust(4) for i in range(len(grid))])
    print(header)
    print("-" * len(header))

    rows_to_show = min(6, len(grid[0]))
    for k in range(rows_to_show):
        row_str = f"Ply{k:02d}: "
        for p in range(len(grid)):
            val = grid[p][k]
            row_str += f"{val}".ljust(5)
        print(row_str)


if __name__ == "__main__":
    run_gold_standard_demo()
