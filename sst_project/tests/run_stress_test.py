import pathlib
import sys

from ortools.sat.python import cp_model

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "src"))

from sst_engine import SSTInputData, SSTModelBuilder  # noqa: E402


def pretty_print(grid):
    print("\nSolved stacking table (angle or '-' for drop):")
    for p_idx, row in enumerate(grid):
        print(f"Panel {p_idx}: " + " ".join(row))


def main():
    data = SSTInputData(
        panel_thicknesses=[20, 18, 16, 14, 12],
        fixed_cells={(2, 5): 90},  # conflict trigger in mid stack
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
        },
    )

    builder = SSTModelBuilder(data)
    builder.create_variables()
    builder.add_continuity_constraints()
    builder.add_user_constraints()
    builder.add_design_rules()
    builder.add_advanced_rules()
    builder.add_drop_rules()

    solver = builder.solve()
    if builder.last_status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return

    grid = builder.format_solution_grid(solver)
    pretty_print(grid)
    if builder.cost_terms:
        print(f"\nObjective (total penalty): {solver.ObjectiveValue()}")
    else:
        print("\nObjective (total penalty): 0 (feasibility model)")


if __name__ == "__main__":
    main()
