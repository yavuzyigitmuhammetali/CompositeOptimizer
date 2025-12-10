import pathlib
import sys

from ortools.sat.python import cp_model

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "src"))

from sst_engine import SSTInputData, SSTModelBuilder  # noqa: E402
from sst_validator import SSTValidator  # noqa: E402


def pretty_print(grid):
    print("\nSolved stacking table (angle or '-' for drop):")
    for p_idx, row in enumerate(grid):
        print(f"Panel {p_idx}: " + " ".join(row))


def main():
    target_counts = {4: {0: 16, 90: 16, 45: 4, -45: 4}}
    data = SSTInputData(
        panel_thicknesses=[72, 64, 56, 48, 40, 32, 24, 16],
        fixed_cells={},  # no fixed cells to keep feasibility higher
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

    solver = builder.solve()
    if builder.last_status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        print("Monster test infeasible.")
        return

    grid = builder.format_solution_grid(solver)
    pretty_print(grid)
    if builder.cost_terms:
        print(f"\nObjective (total penalty): {solver.ObjectiveValue()}")
    else:
        print("\nObjective (total penalty): 0 (feasibility model)")

    print("\nValidator Report:")
    validator = SSTValidator(grid)
    sym_ok, sym_viol = validator.check_symmetry()
    print(f"- Symmetry: {'OK' if sym_ok else 'FAIL'}; Violations: {sym_viol}")
    cont_ok, cont_viol = validator.check_continuity()
    print(f"- Continuity: {'OK' if cont_ok else 'FAIL'}; Violations: {cont_viol[:5]}{'...' if len(cont_viol) > 5 else ''}")
    grp_ok, grp_viol = validator.check_grouping(limit=3)
    print(f"- Grouping(limit=3): {'OK' if grp_ok else 'FAIL'}; Count: {len(grp_viol)}")
    balance = validator.check_balance()
    print(f"- Balance deltas (panel, +45_minus_-45): {balance}")
    drop_ok, drop_viol = validator.check_drop_staggering(symmetry=True)
    print(f"- Drop staggering: {'OK' if drop_ok else 'FAIL'}; Violations: {drop_viol}")
    tgt_ok, tgt_viol = validator.check_target_counts(target_counts)
    print(f"- Target counts: {'OK' if tgt_ok else 'FAIL'}; Violations: {tgt_viol}")


if __name__ == "__main__":
    main()
