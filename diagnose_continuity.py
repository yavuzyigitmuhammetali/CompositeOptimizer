#!/usr/bin/env python3
"""
========================================================================
           CONTINUITY BUG DIAGNOSTIC - Identity Rule Violation Check
========================================================================
Author: Lead Algorithms Auditor
Date: December 2024

PURPOSE:
This script diagnoses whether the CompositeOptimizer enforces the 
"Identity Rule" for continuous plies:

    THE PHYSICS:
    A composite ply is a continuous sheet of material. It CANNOT change
    its orientation angle as it crosses from Panel P to Panel P+1.
    
    IDENTITY RULE:
    IF a ply exists in BOTH Panel P AND Panel P+1,
    THEN Angle[P, i] MUST EQUAL Angle[P+1, i]

HYPOTHESIS:
The current code enforces "Topological Continuity" (existence implication)
but FAILS to enforce "Angle Equality" when blending=False.

This is physically impossible - the same continuous ply cannot have
different angles in adjacent panels.

TEST CASE:
- 2 Panels: 10 plies each (no drops - all plies shared)
- Configuration: continuity=True, blending=False
- Expected Bug: Plies at same index will have DIFFERENT angles

OUTPUT:
- Count of "Mutations" (angle mismatches at same ply index)
- If Mutations > 0, the Identity Constraint is MISSING from the model

========================================================================
"""

import sys
import numpy as np
from typing import List, Tuple, Dict

# Import the optimizer under test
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


def diagnose_identity_violations(optimizer: CompositeOptimizer) -> Dict:
    """
    Check every ply index for Identity Rule violations.
    
    IDENTITY RULE:
    For ply index i, if BOTH Panel P and Panel P+1 have a non-DROP ply,
    then the angles MUST be identical.
    
    A violation means the same physical ply has different angles in
    adjacent panels - PHYSICALLY IMPOSSIBLE.
    
    Returns:
        Dictionary containing:
        - total_mutations: Count of angle mismatches
        - mutations: List of (panel_p, panel_p+1, ply_index, angle_p, angle_p+1)
        - shared_plies: Count of plies that exist in both adjacent panels
    """
    if optimizer.solution_matrix is None:
        return {"error": "No solution matrix available"}
    
    results = {
        "total_mutations": 0,
        "mutations": [],
        "shared_plies_by_transition": {},
        "identity_valid": True
    }
    
    # Check each adjacent panel pair
    for p in range(optimizer.n_panels - 1):
        thickness_p = optimizer.panel_thicknesses[p]
        thickness_p1 = optimizer.panel_thicknesses[p + 1]
        
        # Shared ply indices are those within the minimum thickness
        shared_count = min(thickness_p, thickness_p1)
        results["shared_plies_by_transition"][p] = shared_count
        
        print(f"\n  Checking Transition: Panel {p} ({thickness_p} plies) -> Panel {p+1} ({thickness_p1} plies)")
        print(f"  Shared Ply Indices: 0 to {shared_count - 1} ({shared_count} total)")
        
        # Check each shared ply index
        for i in range(shared_count):
            angle_p = optimizer.solution_matrix[p, i]
            angle_p1 = optimizer.solution_matrix[p + 1, i]
            
            # Both plies should exist (not DROP) in the shared range
            p_exists = (angle_p != Angle.DROP)
            p1_exists = (angle_p1 != Angle.DROP)
            
            if p_exists and p1_exists:
                # IDENTITY CHECK: Same ply index in adjacent panels MUST have same angle
                if angle_p != angle_p1:
                    results["total_mutations"] += 1
                    results["identity_valid"] = False
                    
                    mutation = {
                        "panel_left": p,
                        "panel_right": p + 1,
                        "ply_index": i,
                        "angle_left": angle_p,
                        "angle_right": angle_p1,
                        "angle_left_display": ANGLE_DISPLAY[angle_p],
                        "angle_right_display": ANGLE_DISPLAY[angle_p1]
                    }
                    results["mutations"].append(mutation)
    
    return results


def run_diagnostic():
    """
    Run the Identity Rule diagnostic on a simple 2-panel equal-thickness case.
    
    WHY EQUAL THICKNESS:
    - With 10 plies in both panels, ALL 10 plies are shared
    - If continuity + angle equality were properly enforced, ALL 10 plies
      would have IDENTICAL angles in both panels
    - Any difference proves the Identity Constraint is MISSING
    """
    print_header("CONTINUITY BUG DIAGNOSTIC - Identity Rule Violation Check")
    
    print("""
    THE PHYSICS OF COMPOSITE PLY CONTINUITY:
    ═══════════════════════════════════════════════════════════════════════
    
    A composite ply is a CONTINUOUS SHEET of pre-impregnated carbon fiber.
    When this sheet extends across multiple panels, it CANNOT physically
    change its fiber orientation angle at the panel boundary.
    
    IDENTITY RULE:
    ─────────────────────────────────────────────────────────────────────────
    IF Ply[P, i] != DROP  AND  Ply[P+1, i] != DROP
    THEN Angle[P, i] MUST EQUAL Angle[P+1, i]
    ─────────────────────────────────────────────────────────────────────────
    
    A violation of this rule represents a PHYSICAL IMPOSSIBILITY.
    
    ═══════════════════════════════════════════════════════════════════════
    """)
    
    # =================================================================
    # TEST CASE: 2 Panels, 10 Plies Each (No Drops - All Plies Shared)
    # =================================================================
    
    print_subheader("TEST CONFIGURATION")
    print("""
    Panels:      2 (Panel 0 and Panel 1)
    Thickness:   10 plies each (equal thickness = NO DROPS)
    Shared:      ALL 10 plies exist in BOTH panels
    
    Constraint Config:
    - continuity = True   (topological: if exists in P+1, exists in P)
    - blending   = False  (angle equality OFF - THE SUSPECTED BUG)
    
    EXPECTED BUG:
    With blending=False, the solver is FREE to assign DIFFERENT angles
    to the same ply index in different panels. This is physically wrong.
    """)
    
    panel_thicknesses = [10, 10]  # Equal thickness = all plies shared
    
    print_subheader("Creating Optimizer")
    optimizer = CompositeOptimizer(panel_thicknesses)
    
    # Configure with continuity=True, blending=False (the suspected buggy config)
    optimizer.add_rules(
        symmetry=True,
        balance=True,
        covering=True,
        continuity=True,   # HARD: Topological continuity
        blending=False,    # OFF: This is where the bug hides!
        ten_percent_rule=True,
        contiguity=True,
        disorientation=True,
        staggering=True,
        center_drop=True
    )
    
    print_subheader("Solving")
    success = optimizer.solve(time_limit=60.0)
    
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
    
    print_subheader("SOLUTION MATRIX (Visual Inspection)")
    
    print("\n  Row 0 = Ply 0 (should be IDENTICAL across panels)")
    print("  Row 1 = Ply 1 (should be IDENTICAL across panels)")
    print("  ... and so on for all shared plies\n")
    
    # Print header
    header = "  Ply Index |"
    for p in range(optimizer.n_panels):
        header += f" Panel {p} |"
    print(header)
    print("  " + "-" * (len(header) - 2))
    
    # Print each ply row
    for i in range(optimizer.max_plies):
        row = f"  Ply {i:2d}     |"
        angles = []
        for p in range(optimizer.n_panels):
            angle_code = optimizer.solution_matrix[p, i]
            angle_str = ANGLE_DISPLAY.get(angle_code, '?')
            angles.append(angle_code)
            row += f" {angle_str:>5}  |"
        
        # Mark mismatches
        if len(set(angles)) > 1 and Angle.DROP not in angles:
            row += " ← MUTATION!"
        
        print(row)
    
    # =================================================================
    # DIAGNOSTIC: Count Identity Violations
    # =================================================================
    
    print_subheader("IDENTITY RULE DIAGNOSTIC")
    
    diagnosis = diagnose_identity_violations(optimizer)
    
    total_mutations = diagnosis["total_mutations"]
    
    print(f"\n  ┌─────────────────────────────────────────────────────────────────────┐")
    print(f"  │  TOTAL MUTATIONS (Angle Mismatches at Same Ply Index): {total_mutations:>5}       │")
    print(f"  └─────────────────────────────────────────────────────────────────────┘")
    
    if total_mutations > 0:
        print("\n  ❌ BUG CONFIRMED: Identity Rule is NOT enforced!")
        print("\n  Mutation Details:")
        print("  ─────────────────────────────────────────────────────────────────────")
        
        for mut in diagnosis["mutations"]:
            print(f"    Ply {mut['ply_index']:2d}: Panel {mut['panel_left']} = {mut['angle_left_display']:>4} "
                  f"  ≠  Panel {mut['panel_right']} = {mut['angle_right_display']:>4}")
        
        print("\n  " + "═" * 71)
        print("  ROOT CAUSE ANALYSIS:")
        print("  " + "═" * 71)
        print("""
    The `_add_continuity_constraint()` method only enforces TOPOLOGICAL
    continuity (existence implication):
    
        E[p+1, i] => E[p, i]  (If exists in thinner, must exist in thicker)
    
    But it does NOT enforce ANGLE EQUALITY:
    
        E[p, i] AND E[p+1, i] => X[p, i] == X[p+1, i]  ← MISSING!
    
    The `_add_blending_constraint()` enforces angle equality, but only
    when blending=True. However, physically, continuous plies MUST have
    the same angle regardless of the "blending" setting.
    
    FIX REQUIRED:
    Add Identity Constraint to `_add_continuity_constraint()`:
    
        for i in range(min_thickness):
            self.model.Add(self.X[p, i] == self.X[p+1, i])
    
    This ensures that any ply existing in BOTH panels has the SAME angle.
        """)
    else:
        print("\n  ✅ PASS: All shared plies have identical angles.")
        print("     Identity Rule is properly enforced (or solver found a lucky solution).")
    
    # =================================================================
    # FINAL VERDICT
    # =================================================================
    
    print_subheader("FINAL VERDICT")
    
    if total_mutations > 0:
        print(f"""
    ┌─────────────────────────────────────────────────────────────────────────┐
    │                                                                         │
    │   🚨 BUG CONFIRMED: IDENTITY CONSTRAINT IS MISSING FROM CP-SAT MODEL   │
    │                                                                         │
    │   Mutations Found: {total_mutations:>3}                                              │
    │                                                                         │
    │   The solver assigned DIFFERENT angles to the SAME physical ply        │
    │   in adjacent panels. This is PHYSICALLY IMPOSSIBLE.                   │
    │                                                                         │
    │   ACTION REQUIRED:                                                      │
    │   Add angle equality constraint for all shared plies in                │
    │   `_add_continuity_constraint()` or always enforce it regardless       │
    │   of the `blending` flag.                                              │
    │                                                                         │
    └─────────────────────────────────────────────────────────────────────────┘
        """)
        return False
    else:
        print("""
    ┌─────────────────────────────────────────────────────────────────────────┐
    │                                                                         │
    │   ✅ NO MUTATIONS DETECTED                                             │
    │                                                                         │
    │   All shared plies have identical angles across panels.                │
    │   Note: Re-run multiple times to ensure this wasn't luck.              │
    │                                                                         │
    └─────────────────────────────────────────────────────────────────────────┘
        """)
        return True


if __name__ == "__main__":
    print("\n" + "█" * 75)
    print("█" + " " * 73 + "█")
    print("█           CONTINUITY BUG DIAGNOSTIC - IDENTITY RULE CHECK           █")
    print("█                  Proving Physical Impossibility                      █")
    print("█" + " " * 73 + "█")
    print("█" * 75)
    
    passed = run_diagnostic()
    
    print("\n" + "█" * 75)
    if not passed:
        print("█  RESULT: BUG CONFIRMED - Identity Constraint Missing from Model    █")
    else:
        print("█  RESULT: No mutations detected in this run                          █")
    print("█" * 75 + "\n")
    
    sys.exit(0 if passed else 1)

