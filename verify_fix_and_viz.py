#!/usr/bin/env python3
"""
========================================================================
           IDENTITY CONSTRAINT FIX VERIFICATION & VISUALIZATION
========================================================================
Author: Senior Python Developer / Physics Engine Architect
Date: December 2024

PURPOSE:
This script verifies that the IDENTITY CONSTRAINT fix is working correctly.
After the fix, continuous plies MUST have the same angle across all panels
where they exist.

THE FIX APPLIED:
In `_add_continuity_constraint()`, we added:
    model.Add(X[p, i] == X[p+1, i]).OnlyEnforceIf(E[p+1, i])

This ensures that when a ply exists in both Panel P and Panel P+1,
its angle is IDENTICAL in both panels - as physics demands.

TEST SCENARIO:
- 3 Panels: 40 → 30 → 20 plies (aggressive taper)
- Panel 0 shares plies 0-29 with Panel 1
- Panel 1 shares plies 0-19 with Panel 2
- All shared plies MUST have identical angles

PASS CRITERIA:
1. For all i where X[1,i] != DROP: X[0,i] == X[1,i]
2. For all i where X[2,i] != DROP: X[1,i] == X[2,i]
3. Zero mutations across all panel transitions
4. Excel visualization exported successfully

========================================================================
"""

import sys
import numpy as np
from typing import Dict, List, Tuple

# Import the FIXED optimizer
from composite_optimizer import (
    CompositeOptimizer,
    Angle,
    ANGLE_DISPLAY,
    VALID_ANGLES
)


def print_header(title: str) -> None:
    """Print a formatted section header."""
    print("\n" + "=" * 75)
    print(f"  {title}")
    print("=" * 75)


def print_subheader(subtitle: str) -> None:
    """Print a formatted subsection header."""
    print(f"\n{'─' * 75}")
    print(f"  {subtitle}")
    print(f"{'─' * 75}")


def verify_identity_constraint(optimizer: CompositeOptimizer) -> Tuple[bool, int, List[Dict]]:
    """
    Verify that the Identity Constraint is now enforced.
    
    IDENTITY RULE:
    For every ply index i, if Ply[P, i] != DROP and Ply[P+1, i] != DROP,
    then Angle[P, i] MUST EQUAL Angle[P+1, i].
    
    Returns:
        (passed, mutation_count, mutation_details)
    """
    if optimizer.solution_matrix is None:
        return False, -1, [{"error": "No solution matrix"}]
    
    mutations = []
    total_mutations = 0
    
    # Check each adjacent panel pair
    for p in range(optimizer.n_panels - 1):
        thickness_p = optimizer.panel_thicknesses[p]
        thickness_p1 = optimizer.panel_thicknesses[p + 1]
        
        # Shared plies are those within the thinner panel's thickness
        shared_count = min(thickness_p, thickness_p1)
        
        print(f"\n  Checking Panel {p} ({thickness_p} plies) ↔ Panel {p+1} ({thickness_p1} plies)")
        print(f"  Shared Indices: 0 to {shared_count - 1} ({shared_count} plies)")
        
        panel_mutations = 0
        
        for i in range(shared_count):
            angle_p = optimizer.solution_matrix[p, i]
            angle_p1 = optimizer.solution_matrix[p + 1, i]
            
            # Both should exist (not DROP) in shared range
            p_exists = (angle_p != Angle.DROP)
            p1_exists = (angle_p1 != Angle.DROP)
            
            if p_exists and p1_exists:
                # IDENTITY CHECK: Must be equal
                if angle_p != angle_p1:
                    total_mutations += 1
                    panel_mutations += 1
                    mutations.append({
                        "panel_left": p,
                        "panel_right": p + 1,
                        "ply_index": i,
                        "angle_left": ANGLE_DISPLAY[angle_p],
                        "angle_right": ANGLE_DISPLAY[angle_p1]
                    })
        
        if panel_mutations == 0:
            print(f"  ✅ All {shared_count} shared plies have IDENTICAL angles")
        else:
            print(f"  ❌ {panel_mutations} MUTATIONS detected!")
    
    passed = (total_mutations == 0)
    return passed, total_mutations, mutations


def verify_specific_assertions(optimizer: CompositeOptimizer) -> bool:
    """
    Run specific assertions as requested:
    - Assert X[0,i] == X[1,i] for all i where X[1,i] != DROP
    - Assert X[1,i] == X[2,i] for all i where X[2,i] != DROP
    """
    if optimizer.solution_matrix is None:
        print("  ❌ No solution matrix available")
        return False
    
    all_passed = True
    
    # Assertion 1: X[0,i] == X[1,i] for all i where X[1,i] != DROP
    print("\n  ASSERTION 1: X[0,i] == X[1,i] for all i where X[1,i] != DROP")
    print("  " + "-" * 65)
    
    thickness_1 = optimizer.panel_thicknesses[1]
    failures_01 = []
    
    for i in range(thickness_1):
        x_0 = optimizer.solution_matrix[0, i]
        x_1 = optimizer.solution_matrix[1, i]
        
        if x_1 != Angle.DROP:
            if x_0 != x_1:
                failures_01.append((i, ANGLE_DISPLAY[x_0], ANGLE_DISPLAY[x_1]))
    
    if len(failures_01) == 0:
        print(f"  ✅ PASSED: All {thickness_1} plies in Panel 1 match Panel 0")
    else:
        print(f"  ❌ FAILED: {len(failures_01)} mismatches found:")
        for idx, ang_0, ang_1 in failures_01[:10]:  # Show first 10
            print(f"      Ply {idx}: Panel 0 = {ang_0}, Panel 1 = {ang_1}")
        all_passed = False
    
    # Assertion 2: X[1,i] == X[2,i] for all i where X[2,i] != DROP
    print("\n  ASSERTION 2: X[1,i] == X[2,i] for all i where X[2,i] != DROP")
    print("  " + "-" * 65)
    
    thickness_2 = optimizer.panel_thicknesses[2]
    failures_12 = []
    
    for i in range(thickness_2):
        x_1 = optimizer.solution_matrix[1, i]
        x_2 = optimizer.solution_matrix[2, i]
        
        if x_2 != Angle.DROP:
            if x_1 != x_2:
                failures_12.append((i, ANGLE_DISPLAY[x_1], ANGLE_DISPLAY[x_2]))
    
    if len(failures_12) == 0:
        print(f"  ✅ PASSED: All {thickness_2} plies in Panel 2 match Panel 1")
    else:
        print(f"  ❌ FAILED: {len(failures_12)} mismatches found:")
        for idx, ang_1, ang_2 in failures_12[:10]:
            print(f"      Ply {idx}: Panel 1 = {ang_1}, Panel 2 = {ang_2}")
        all_passed = False
    
    return all_passed


def run_verification():
    """
    Run the complete verification suite for the Identity Constraint fix.
    """
    print_header("IDENTITY CONSTRAINT FIX VERIFICATION")
    
    print("""
    ═══════════════════════════════════════════════════════════════════════
    THE FIX APPLIED TO `_add_continuity_constraint()`:
    ═══════════════════════════════════════════════════════════════════════
    
    For each adjacent panel pair (p, p+1) and each shared ply index i:
    
        model.Add(X[p, i] == X[p+1, i]).OnlyEnforceIf(E[p+1, i])
    
    This enforces: "If a ply EXISTS in both panels, its angle MUST be equal"
    
    This is the physical reality of continuous composite ply sheets.
    ═══════════════════════════════════════════════════════════════════════
    """)
    
    # =================================================================
    # TEST SETUP: 3 Panels with aggressive taper
    # =================================================================
    
    print_subheader("TEST CONFIGURATION")
    print("""
    Panels:      3 (aggressive taper)
    Thicknesses: 40 → 30 → 20 plies
    
    Shared Plies:
    - Panel 0 ↔ Panel 1: Plies 0-29 (30 shared)
    - Panel 1 ↔ Panel 2: Plies 0-19 (20 shared)
    
    Configuration:
    - continuity = True  (THE FIX IS HERE)
    - blending   = False (no longer matters - continuity handles it)
    
    EXPECTED RESULT (POST-FIX):
    - ZERO mutations across all panel transitions
    - All shared plies have identical angles
    """)
    
    panel_thicknesses = [40, 30, 20]
    
    print_subheader("Creating Optimizer")
    optimizer = CompositeOptimizer(panel_thicknesses)
    
    # Configure with continuity=True (now includes identity constraint)
    optimizer.add_rules(
        symmetry=True,
        balance=True,
        covering=True,
        continuity=True,   # This now includes the Identity Constraint!
        blending=False,    # Not needed - continuity handles angle equality
        ten_percent_rule=True,
        contiguity=True,
        disorientation=True,
        staggering=True,
        center_drop=True
    )
    
    # =================================================================
    # SOLVE
    # =================================================================
    
    print_subheader("Solving with Fixed Continuity Constraint")
    success = optimizer.solve(time_limit=120.0)
    
    if not success:
        print(f"\n  ❌ SOLVER FAILED: {optimizer.solve_status}")
        return False
    
    print(f"\n  ✅ SOLUTION FOUND")
    print(f"     Status: {optimizer.solve_status}")
    print(f"     Time: {optimizer.solve_time:.2f}s")
    print(f"     Penalty: {optimizer.fitness_score}")
    
    # =================================================================
    # DISPLAY SOLUTION MATRIX
    # =================================================================
    
    print_subheader("SOLUTION MATRIX")
    
    # Print header
    header = "  Ply Index |"
    for p in range(optimizer.n_panels):
        thickness = optimizer.panel_thicknesses[p]
        header += f" Panel {p} (t={thickness}) |"
    print(header)
    print("  " + "-" * (len(header) - 2))
    
    # Print each ply row, highlighting shared regions
    for i in range(optimizer.max_plies):
        row = f"  Ply {i:2d}     |"
        angles = []
        for p in range(optimizer.n_panels):
            angle_code = optimizer.solution_matrix[p, i]
            angle_str = ANGLE_DISPLAY.get(angle_code, '?')
            angles.append(angle_code)
            row += f"    {angle_str:>5}    |"
        
        # Check for mutations among non-DROP angles
        non_drop_angles = [a for a in angles if a != Angle.DROP]
        has_mutation = len(set(non_drop_angles)) > 1
        
        if has_mutation:
            row += " ← MUTATION!"
        elif len(non_drop_angles) > 1:
            row += " ✓ identical"
        
        print(row)
    
    # =================================================================
    # VERIFICATION TESTS
    # =================================================================
    
    print_subheader("IDENTITY CONSTRAINT VERIFICATION")
    
    passed, mutation_count, mutations = verify_identity_constraint(optimizer)
    
    print(f"\n  ┌─────────────────────────────────────────────────────────────────────┐")
    print(f"  │  TOTAL MUTATIONS: {mutation_count:>3}                                             │")
    print(f"  └─────────────────────────────────────────────────────────────────────┘")
    
    if mutations:
        print("\n  MUTATION DETAILS:")
        for mut in mutations[:15]:  # Show first 15
            print(f"    Ply {mut['ply_index']:2d}: Panel {mut['panel_left']} = {mut['angle_left']:>4} "
                  f"≠ Panel {mut['panel_right']} = {mut['angle_right']:>4}")
    
    # =================================================================
    # SPECIFIC ASSERTIONS
    # =================================================================
    
    print_subheader("SPECIFIC ASSERTIONS")
    assertions_passed = verify_specific_assertions(optimizer)
    
    # =================================================================
    # EXCEL EXPORT
    # =================================================================
    
    print_subheader("EXCEL VISUALIZATION EXPORT")
    
    excel_filename = "sst_fixed_viz.xlsx"
    export_success = optimizer.export_to_excel(excel_filename)
    
    if export_success:
        print(f"\n  ✅ Excel file generated: {excel_filename}")
        print(f"     📊 Sheets: 'SST Solution', 'Legend', 'Statistics'")
    else:
        print(f"\n  ❌ Excel export FAILED")
    
    # =================================================================
    # PENALTY BREAKDOWN
    # =================================================================
    
    print_subheader("PENALTY BREAKDOWN")
    print(f"\n  Total Penalty: {optimizer.fitness_score}")
    print("  " + "-" * 65)
    
    for constraint, cost in optimizer.penalty_breakdown.items():
        indicator = "✓" if cost == 0 else "⚠"
        print(f"  {indicator} {constraint:20s} {cost:>8}")
    
    # =================================================================
    # FINAL VERDICT
    # =================================================================
    
    print_subheader("FINAL VERDICT")
    
    all_tests_passed = passed and assertions_passed and export_success
    
    if all_tests_passed:
        print("""
    ┌─────────────────────────────────────────────────────────────────────────┐
    │                                                                         │
    │   🎉 ALL TESTS PASSED - IDENTITY CONSTRAINT FIX VERIFIED!              │
    │                                                                         │
    │   ✅ Zero mutations across all panel transitions                       │
    │   ✅ All shared plies have identical angles                            │
    │   ✅ Physical continuity is now enforced                               │
    │   ✅ Excel visualization exported successfully                         │
    │                                                                         │
    │   The fix to `_add_continuity_constraint()` is WORKING correctly.      │
    │                                                                         │
    └─────────────────────────────────────────────────────────────────────────┘
        """)
    else:
        print("""
    ┌─────────────────────────────────────────────────────────────────────────┐
    │                                                                         │
    │   ❌ VERIFICATION FAILED - FIX NOT WORKING                             │
    │                                                                         │
    │   Some tests did not pass. Review the output above for details.        │
    │                                                                         │
    └─────────────────────────────────────────────────────────────────────────┘
        """)
    
    return all_tests_passed


if __name__ == "__main__":
    print("\n" + "█" * 75)
    print("█" + " " * 73 + "█")
    print("█      IDENTITY CONSTRAINT FIX VERIFICATION & VISUALIZATION          █")
    print("█              Proving the Physics Bug is Fixed                       █")
    print("█" + " " * 73 + "█")
    print("█" * 75)
    
    passed = run_verification()
    
    print("\n" + "█" * 75)
    if passed:
        print("█  RESULT: ✅ FIX VERIFIED - Identity Constraint Working Correctly    █")
    else:
        print("█  RESULT: ❌ VERIFICATION FAILED - Review Output Above               █")
    print("█" * 75 + "\n")
    
    sys.exit(0 if passed else 1)

