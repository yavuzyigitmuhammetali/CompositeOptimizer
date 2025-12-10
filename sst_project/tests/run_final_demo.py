import pathlib
import sys

from ortools.sat.python import cp_model

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "src"))

from sst_core import SSTInputData, SSTModelBuilder  # noqa: E402


def pretty_print(grid, title):
    print(f"\n{title}")
    for p_idx, row in enumerate(grid):
        print(f"Panel {p_idx}: " + " ".join(row))


def run_scenario(name: str, data: SSTInputData) -> None:
    print(f"\n========== {name} ==========")
    builder = SSTModelBuilder(data)
    builder.create_variables()
    builder.add_continuity_constraints()
    builder.add_user_constraints()
    builder.add_design_rules()
    builder.add_advanced_rules()
    builder.add_drop_rules()

    solver, grid = builder.solve()
    if builder.last_status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        print("Scenario infeasible.")
        return
    pretty_print(grid, "Solved stacking table (angle or '-' for drop):")
    if builder.cost_components:
        print(f"Objective (total penalty): {solver.ObjectiveValue()}")
    else:
        print("Objective (total penalty): 0")


def main():
    # Scenario 1: Standard Aerospace Case
    data1 = SSTInputData(
        panel_thicknesses=[32, 28, 24, 20, 16],
        fixed_cells={},
        target_counts={},
        rules_config={
            "symmetry_is_hard": True,
            "balance_is_hard": False,
            "balance_weight": 10,
            "grouping_is_hard": True,
            "grouping_limit": 3,
            "orientation_is_hard": False,
            "orientation_weight": 20,
            "external_is_hard": True,
            "distribution_is_hard": True,
            "distribution_d_max": 8,
            "targets_are_hard": True,
            "drop_staggering_is_hard": True,
        },
    )

    # Scenario 2: "Impossible" user request (soft balance)
    data2 = SSTInputData(
        panel_thicknesses=[10, 8, 6],
        fixed_cells={
            (0, 4): 90,
            (0, 5): 0,
            (0, 6): 90,
        },
        target_counts={},
        rules_config={
            "symmetry_is_hard": False,  # allow non-symmetric to satisfy user fix
            "balance_is_hard": False,
            "balance_weight": 100,
            "grouping_is_hard": True,
            "grouping_limit": 2,
            "orientation_is_hard": False,
            "orientation_weight": 10,
            "external_is_hard": True,
            "distribution_is_hard": False,
            "drop_staggering_is_hard": True,
        },
    )

    run_scenario("Scenario 1: Standard Aerospace Case", data1)
    run_scenario("Scenario 2: 'Impossible' user request", data2)


if __name__ == "__main__":
    main()
