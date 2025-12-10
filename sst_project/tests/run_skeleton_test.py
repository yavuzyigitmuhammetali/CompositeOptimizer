import pathlib
import sys

from ortools.sat.python import cp_model

# Ensure src/ is on the import path for this standalone script.
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "src"))

from sst_engine import SSTInputData, SSTModelBuilder  # noqa: E402


def pretty_print(grid):
    print("\nSolved stacking table (angle or '-' for drop):")
    for p_idx, row in enumerate(grid):
        print(f"Panel {p_idx}: " + " ".join(row))


def main():
    data = SSTInputData(
        panel_thicknesses=[10, 8, 6],
        fixed_cells={(0, 0): 45},
        rules_config={
            "symmetry_is_hard": True,
            "balance_is_hard": False,
            "balance_weight": 5,
            "grouping_is_hard": True,
            "grouping_limit": 2,
            "orientation_is_hard": False,
            "orientation_weight": 3,
        },
    )

    builder = SSTModelBuilder(data)
    builder.create_variables()
    builder.add_continuity_constraints()
    builder.add_user_constraints()
    builder.add_design_rules()

    solver = builder.solve()
    if builder.last_status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return

    grid = builder.format_solution_grid(solver)
    pretty_print(grid)


if __name__ == "__main__":
    main()
