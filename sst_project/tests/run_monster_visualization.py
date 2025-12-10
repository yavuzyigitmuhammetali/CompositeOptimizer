import pathlib
import sys

from ortools.sat.python import cp_model

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "src"))

from sst_core import SSTInputData, SSTModelBuilder, SSTValidator  # noqa: E402
from sst_visualizer import generate_excel_report  # noqa: E402


def summarize_cost(builder: SSTModelBuilder, solver: cp_model.CpSolver) -> int:
    total = 0
    for comp in builder.cost_components:
        val = solver.Value(comp["var"])  # type: ignore[index]
        weight = int(comp["weight"])  # type: ignore[index]
        total += val * weight
    return total


def main():
    target_counts = {4: {0: 16, 90: 16, 45: 4, -45: 4}}
    data = SSTInputData(
        panel_thicknesses=[72, 64, 56, 48, 40, 32, 24, 16],
        fixed_cells={},
        target_counts=target_counts,
        rules_config={
            "symmetry_is_hard": True,
            "balance_is_hard": False,
            "balance_weight": 10,
            "grouping_is_hard": True,
            "grouping_limit": 3,
            "orientation_is_hard": False,
            "orientation_weight": 50,
            "external_is_hard": True,
            "distribution_is_hard": True,
            "distribution_d_max": 8,
            "targets_are_hard": True,
            "drop_staggering_is_hard": True,
        },
    )

    builder = SSTModelBuilder(data)
    builder.create_variables()
    builder.add_continuity_constraints()
    builder.add_user_constraints()
    builder.add_design_rules()
    builder.add_advanced_rules()
    builder.add_drop_rules()

    solver, grid = builder.solve(time_limit=30.0, num_workers=8)
    if builder.last_status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        print("Monster visualization infeasible.")
        return

    # Run validator
    validator = SSTValidator(grid)
    sym_ok, _ = validator.check_symmetry()
    cont_ok, _ = validator.check_continuity()
    grp_ok, _ = validator.check_grouping(limit=3)
    drop_ok, _ = validator.check_drop_staggering(symmetry=True)
    tgt_ok, _ = validator.check_target_counts(target_counts)
    balance = validator.check_balance()

    total_penalty = summarize_cost(builder, solver)
    report = {
        "Symmetry": "OK" if sym_ok else "FAIL",
        "Continuity": "OK" if cont_ok else "FAIL",
        "Grouping(3)": "OK" if grp_ok else "FAIL",
        "Drop Staggering": "OK" if drop_ok else "FAIL",
        "Targets": "OK" if tgt_ok else "FAIL",
        "Soft Penalty": total_penalty,
        "Balance deltas": balance,
    }

    out_path = generate_excel_report(grid, data, report, filename="sst_monster.xlsx")
    print(f"Excel report generated at {out_path}")


if __name__ == "__main__":
    main()
