from __future__ import annotations

import pathlib
import sys
from typing import Dict, List, Tuple

from ortools.sat.python import cp_model

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "src"))

from sst_core import SSTInputData, SSTModelBuilder  # noqa: E402
from sst_validator import SSTValidator  # noqa: E402
from sst_visualizer import generate_excel_report  # noqa: E402


ANGLES = [0, 90, 45, -45]


def build_realistic_targets(thicknesses: List[int]) -> Dict[int, Dict[int, int]]:
    """Hard target counts per panel for {0, 90, 45, -45}.

    Engineering validity constraints for compatibility with:
    - hard symmetry: all counts even
    - hard balance: 45 count == -45 count
    - exact panel thickness: sum == thickness
    """
    targets: Dict[int, Dict[int, int]] = {
        0: {0: 12, 90: 12, 45: 24, -45: 24},  # 72
        1: {0: 10, 90: 10, 45: 22, -45: 22},  # 64
        2: {0: 8, 90: 8, 45: 20, -45: 20},  # 56
        3: {0: 8, 90: 8, 45: 16, -45: 16},  # 48
        4: {0: 6, 90: 6, 45: 14, -45: 14},  # 40
        5: {0: 4, 90: 4, 45: 12, -45: 12},  # 32
        6: {0: 4, 90: 4, 45: 8, -45: 8},  # 24
        7: {0: 2, 90: 2, 45: 6, -45: 6},  # 16
    }

    if len(thicknesses) != 8:
        raise ValueError("This demo expects exactly 8 panels.")

    for panel_idx, thickness in enumerate(thicknesses):
        if panel_idx not in targets:
            raise ValueError(f"Missing targets for panel {panel_idx}.")
        missing = [angle for angle in ANGLES if angle not in targets[panel_idx]]
        if missing:
            raise ValueError(f"Panel {panel_idx} missing angle targets: {missing}")

        if targets[panel_idx][45] != targets[panel_idx][-45]:
            raise ValueError(
                f"Panel {panel_idx} is not balanced: 45={targets[panel_idx][45]} != -45={targets[panel_idx][-45]}"
            )
        odd_counts = {a: targets[panel_idx][a] for a in ANGLES if targets[panel_idx][a] % 2 != 0}
        if odd_counts:
            raise ValueError(f"Panel {panel_idx} has odd counts (breaks hard symmetry): {odd_counts}")

        total = sum(targets[panel_idx][angle] for angle in ANGLES)
        if total != thickness:
            raise ValueError(
                f"Panel {panel_idx} targets sum to {total}, expected thickness {thickness}: {targets[panel_idx]}"
            )

    return targets


def solve_case(data: SSTInputData, *, time_limit: float, num_workers: int) -> Tuple[SSTModelBuilder, cp_model.CpSolver, List[List[str]]]:
    builder = SSTModelBuilder(data)
    builder.create_variables()
    builder.add_continuity_constraints()
    builder.add_user_constraints()
    builder.add_design_rules()
    builder.add_advanced_rules()
    builder.add_drop_rules()

    solver, grid = builder.solve(time_limit=time_limit, num_workers=num_workers)
    return builder, solver, grid


def panel_counts(row: List[str]) -> Dict[int, int]:
    counts = {angle: 0 for angle in ANGLES}
    for v in row:
        if v == "-":
            continue
        counts[int(v)] += 1
    return counts


def print_targets_vs_actual(thicknesses: List[int], targets: Dict[int, Dict[int, int]], grid: List[List[str]]) -> None:
    print("\nRequested Targets vs Actual Counts (Hard Intent Check)")
    header_angles = " ".join(f"{a:>4}" for a in ANGLES)
    print(f"{'Panel':>5} {'Thk':>5} | {'Req':>3} {header_angles} | {'Act':>3} {header_angles} | Result")
    print("-" * (5 + 1 + 5 + 3 + 4 + 1 + 3 + 1 + (4 * 4) + 1 + 1 + 3 + 1 + (4 * 4) + 3 + 7))
    for p_idx, thickness in enumerate(thicknesses):
        req = targets[p_idx]
        act = panel_counts(grid[p_idx])
        ok = all(req[a] == act[a] for a in ANGLES)
        req_str = " ".join(f"{req[a]:>4}" for a in ANGLES)
        act_str = " ".join(f"{act[a]:>4}" for a in ANGLES)
        print(f"{p_idx:>5} {thickness:>5} | {'req':>3} {req_str} | {'act':>3} {act_str} | {'OK' if ok else 'MISMATCH'}")


def build_validator_report(validator: SSTValidator, data: SSTInputData) -> Dict[str, object]:
    grouping_limit = int(data.rules_config.get("grouping_limit", 3))
    sym_ok, _ = validator.check_symmetry()
    cont_ok, cont_viol = validator.check_continuity()
    grp_ok, grp_viol = validator.check_grouping(limit=grouping_limit)
    drop_ok, drop_viol = validator.check_drop_staggering(symmetry=bool(data.rules_config.get("symmetry_is_hard", False)))
    dis_ok, dis_viol = validator.check_disorientation()
    tgt_ok, tgt_mismatches = validator.check_target_counts(data.target_counts)
    buck_raw, buck_norm = validator.check_buckling_score()
    return {
        "Symmetry": "OK" if sym_ok else "FAIL",
        "Continuity issues": len(cont_viol) if not cont_ok else 0,
        "Grouping issues": len(grp_viol) if not grp_ok else 0,
        "Drop staggering issues": len(drop_viol) if not drop_ok else 0,
        "Disorientation": "OK" if dis_ok else f"FAIL ({len(dis_viol)})",
        "Target counts": "OK" if tgt_ok else f"FAIL ({len(tgt_mismatches)})",
        "Buckling Score": f"{buck_raw} (norm={buck_norm:.3f})",
    }


def main() -> None:
    thicknesses = [72, 64, 56, 48, 40, 32, 24, 16]
    targets = build_realistic_targets(thicknesses)

    print("=== SST Gold Standard Final Demo ===")
    print(f"Panels: {len(thicknesses)}")
    print(f"Thicknesses: {thicknesses}")
    print("Material: Carbon Fiber (implied)")

    print("\nStep 1) Build strict, per-panel HARD target counts for all angles (EVEN + BALANCED).")
    print("  - Even counts: required for perfect hard symmetry")
    print("  - Balanced +/-45: required for perfect hard balance")
    for p_idx in range(len(thicknesses)):
        print(f"  - Panel {p_idx} targets (even/balanced): {targets[p_idx]}")

    # Attempt 1: everything hard.
    print("\nAttempt 1) The 'Ideal' Case (Hard Rules + Hard Targets)")
    data_hard = SSTInputData(
        panel_thicknesses=thicknesses,
        fixed_cells={},
        target_counts=targets,
        rules_config={
            "targets_are_hard": True,
            "symmetry_is_hard": True,
            "balance_is_hard": True,
            "disorientation_is_hard": True,
            "grouping_is_hard": True,
            "grouping_limit": 3,
            "orientation_is_hard": True,
            "orientation_min_fraction": 0.10,
            "orientation_max_fraction": 0.67,
            "external_is_hard": True,
            "drop_staggering_is_hard": True,
        },
    )

    builder1, solver1, grid1 = solve_case(data_hard, time_limit=20.0, num_workers=8)
    status1 = builder1.last_status
    status1_name = solver1.StatusName(status1) if status1 is not None else "UNKNOWN"
    if status1 in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        print(f"Attempt 1 (Hard Rules): {status1_name} -> Success.")
        validator1 = SSTValidator(grid1)
        report1 = build_validator_report(validator1, data_hard)
        excel_path = ROOT / "sst_final_demo.xlsx"
        generate_excel_report(grid1, data_hard, report1, filename=str(excel_path))
        print(f"\nExcel report written to: {excel_path}")
        print_targets_vs_actual(thicknesses, targets, grid1)
        first_two = grid1[0][:2]
        print("\nSurface ply pair check (master indices 0..1): " + " ".join(first_two))
        print("Expected: 45 -45 OR -45 45")
        print("\nAttempt 1 succeeded; skipping Attempt 2.")
        return

    print(f"Attempt 1 (Hard Rules): {status1_name} -> Infeasible/Failed as expected (strict rules can conflict).")

    # Attempt 2: keep user targets hard; relax key design rules to soft penalties.
    print("\nAttempt 2) The 'Engineering' Compromise (Hard Targets + Soft Symmetry/Balance/Disorientation)")
    data_compromise = SSTInputData(
        panel_thicknesses=thicknesses,
        fixed_cells={},
        target_counts=targets,
        rules_config={
            "targets_are_hard": True,
            "symmetry_is_hard": False,
            "symmetry_weight": 1000,
            "balance_is_hard": False,
            "balance_weight": 10,
            "disorientation_is_hard": False,
            "disorientation_weight": 50,
            "grouping_is_hard": True,
            "grouping_limit": 3,
            "orientation_is_hard": True,
            "orientation_min_fraction": 0.10,
            "orientation_max_fraction": 0.67,
            "external_is_hard": True,
            "drop_staggering_is_hard": True,
        },
    )

    builder2, solver2, grid2 = solve_case(data_compromise, time_limit=60.0, num_workers=8)
    status2 = builder2.last_status
    status2_name = solver2.StatusName(status2) if status2 is not None else "UNKNOWN"
    if status2 not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        print(f"Attempt 2 (Compromise): {status2_name} -> Failed (unexpected).")
        return

    print(f"Attempt 2 (Compromise): {status2_name} -> Success.")
    print(f"Objective value: {solver2.ObjectiveValue():.0f} (0 means perfect wrt enabled soft penalties)")

    validator = SSTValidator(grid2)
    report = build_validator_report(validator, data_compromise)

    excel_path = ROOT / "sst_final_demo.xlsx"
    generate_excel_report(grid2, data_compromise, report, filename=str(excel_path))
    print(f"\nExcel report written to: {excel_path}")

    print_targets_vs_actual(thicknesses, targets, grid2)

    first_two = grid2[0][:2]
    print("\nSurface ply pair check (master indices 0..1): " + " ".join(first_two))
    print("Expected: 45 -45 OR -45 45")


if __name__ == "__main__":
    main()
