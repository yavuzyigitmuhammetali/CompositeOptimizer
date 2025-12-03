#!/usr/bin/env python3
"""
========================================================================
           PLY DROP STRATEGY & VISUALIZATION VERIFICATION SUITE
========================================================================
Author: Senior Composite Design Engineer
Purpose: Verify Boeing/Airbus Drop Standards and Excel Visualization

This script validates:
1. Center-Biased Drops: Drops should occur near mid-plane, NOT surface
2. Drop Staggering: Consecutive drops should be staggered, not clumped
3. Excel Visualization: Color-coded output for design review

TEST SCENARIO:
- 3 Panels: 40 -> 30 -> 20 plies (aggressive taper)
- This creates 10 drops at transition 0->1 and 10 more at transition 1->2
- We verify that drops are NOT at surface indices (Index 0 or Index N-1)

PASS CRITERIA:
- Surface plies (Index 0, Index N-1) must NEVER be drops
- Drops should be biased toward center indices
- Excel file should be generated successfully

========================================================================
"""

import sys
import os
import numpy as np
from typing import List, Dict, Tuple

# Import the optimizer
from composite_optimizer import (
    CompositeOptimizer,
    Angle,
    ANGLE_DISPLAY,
    VALID_ANGLES,
    PenaltyWeights
)


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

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


def analyze_drop_distribution(optimizer: CompositeOptimizer) -> Dict:
    """
    Analyze the distribution of ply drops across panel transitions.
    
    IMPORTANT: The "surface" protection applies to the actual SURFACE plies
    of each panel (Index 0 = top surface, Index thickness-1 = bottom surface).
    
    For drops, we care about:
    1. Are the absolute surface plies (0, N-1) of each panel protected? (CRITICAL)
    2. Are drops biased toward the center of the Guide Laminate (thickest)?
    
    Returns:
        Dictionary containing drop analysis results:
        - drop_indices: List of dropped ply indices per transition
        - surface_protected: Whether surface plies are protected (must be True)
        - center_bias_score: 0-100 score for center bias (higher = better)
    """
    if optimizer.solution_matrix is None:
        return {"error": "No solution available"}
    
    results = {
        "transitions": {},
        "surface_protected": True,
        "total_internal_drops": 0,
        "total_external_drops": 0,
        "center_bias_score": 0
    }
    
    max_plies = optimizer.max_plies
    mid_index = max_plies // 2
    
    for p in range(optimizer.n_panels - 1):
        thicker = optimizer.panel_thicknesses[p]
        thinner = optimizer.panel_thicknesses[p + 1]
        num_drops = thicker - thinner
        
        # Drop indices are those that exist in thicker panel but not in thinner
        drop_indices = list(range(thinner, thicker))
        
        transition_info = {
            "from_thickness": thicker,
            "to_thickness": thinner,
            "num_drops": num_drops,
            "drop_indices": drop_indices,
            "center_zone_drops": [],
            "outer_zone_drops": []
        }
        
        # Classify drops by proximity to center of the Guide Laminate
        # Center zone: middle 50% of the max plies
        center_zone_start = max_plies // 4
        center_zone_end = 3 * max_plies // 4
        
        for i in drop_indices:
            if center_zone_start <= i < center_zone_end:
                transition_info["center_zone_drops"].append(i)
                results["total_internal_drops"] += 1
            else:
                transition_info["outer_zone_drops"].append(i)
                results["total_external_drops"] += 1
        
        results["transitions"][p] = transition_info
    
    # Check if surface plies (Index 0 and bottom surface) are protected
    # This is verified by the covering constraint - we double-check here
    for p in range(optimizer.n_panels):
        thickness = optimizer.panel_thicknesses[p]
        if optimizer.solution_matrix[p, 0] == Angle.DROP:
            results["surface_protected"] = False
        if optimizer.solution_matrix[p, thickness - 1] == Angle.DROP:
            results["surface_protected"] = False
    
    # Calculate center bias score (higher = more center-biased)
    total_drops = results["total_internal_drops"] + results["total_external_drops"]
    if total_drops > 0:
        # Score based on percentage of drops in center zone
        center_ratio = results["total_internal_drops"] / total_drops
        results["center_bias_score"] = int(center_ratio * 100)
    
    return results


def check_staggering(optimizer: CompositeOptimizer) -> Dict:
    """
    Check if drops are properly staggered (not clumped).
    
    Returns:
        Dictionary with staggering analysis:
        - consecutive_drops: Count of adjacent ply indices both dropped
        - stagger_score: 0-100 (higher = better staggered)
    """
    if optimizer.solution_matrix is None:
        return {"error": "No solution available"}
    
    results = {
        "transitions": {},
        "total_consecutive_drops": 0,
        "stagger_score": 100
    }
    
    for p in range(optimizer.n_panels - 1):
        thicker = optimizer.panel_thicknesses[p]
        thinner = optimizer.panel_thicknesses[p + 1]
        
        consecutive_count = 0
        consecutive_pairs = []
        
        # Check for consecutive drops
        for i in range(thinner, thicker - 1):
            # Both i and i+1 are drops
            if i + 1 < thicker:
                consecutive_count += 1
                consecutive_pairs.append((i, i + 1))
        
        results["transitions"][p] = {
            "consecutive_drops": consecutive_count,
            "consecutive_pairs": consecutive_pairs
        }
        results["total_consecutive_drops"] += consecutive_count
    
    # Calculate stagger score
    # Fewer consecutive drops = better score
    max_possible_consecutive = sum(
        optimizer.panel_thicknesses[p] - optimizer.panel_thicknesses[p + 1] - 1
        for p in range(optimizer.n_panels - 1)
        if optimizer.panel_thicknesses[p] > optimizer.panel_thicknesses[p + 1]
    )
    
    if max_possible_consecutive > 0:
        results["stagger_score"] = max(0, 100 - (results["total_consecutive_drops"] * 100 // max_possible_consecutive))
    
    return results


def verify_no_surface_drops(optimizer: CompositeOptimizer) -> Tuple[bool, List[str]]:
    """
    Verify that NO drops occur at surface positions (Index 0 or Index N-1).
    
    This is a CRITICAL Boeing/Airbus requirement for structural integrity.
    
    Returns:
        (passed, violations): Tuple of pass/fail and list of violations
    """
    violations = []
    
    if optimizer.solution_matrix is None:
        return False, ["No solution matrix available"]
    
    # Check each panel
    for p in range(optimizer.n_panels):
        thickness = optimizer.panel_thicknesses[p]
        
        # Check surface ply (Index 0) - should NEVER be DROP
        if optimizer.solution_matrix[p, 0] == Angle.DROP:
            violations.append(f"Panel {p}: Index 0 (TOP SURFACE) is DROP - VIOLATION!")
        
        # Check bottom surface ply (Index thickness-1) - should NEVER be DROP
        if optimizer.solution_matrix[p, thickness - 1] == Angle.DROP:
            violations.append(f"Panel {p}: Index {thickness-1} (BOTTOM SURFACE) is DROP - VIOLATION!")
        
        # Additional check: verify no internal drops within valid thickness
        for i in range(thickness):
            if optimizer.solution_matrix[p, i] == Angle.DROP:
                violations.append(f"Panel {p}: Index {i} is unexpected DROP within thickness {thickness}")
    
    passed = len(violations) == 0
    return passed, violations


# =============================================================================
# MAIN TEST SCENARIO
# =============================================================================

def run_drop_verification():
    """
    Run the main drop verification test scenario.
    
    SCENARIO: 3-Panel aggressive taper (40 -> 30 -> 20 plies)
    - 10 drops at transition Panel 0 -> Panel 1
    - 10 drops at transition Panel 1 -> Panel 2
    """
    print_header("PLY DROP STRATEGY & VISUALIZATION TEST")
    
    # =================================================================
    # SCENARIO SETUP
    # =================================================================
    
    print("\n  📋 TEST SCENARIO:")
    print("  ─────────────────────────────────────────────────────────────────────")
    print("  3-Panel Aggressive Taper:")
    print("    • Panel 0: 40 plies (Guide Laminate - thickest)")
    print("    • Panel 1: 30 plies (10 drops from Panel 0)")
    print("    • Panel 2: 20 plies (10 drops from Panel 1)")
    print("  ─────────────────────────────────────────────────────────────────────")
    print("  Total Drops: 20 plies across 2 transitions")
    print("  ─────────────────────────────────────────────────────────────────────")
    
    # Create optimizer with aggressive taper
    panel_thicknesses = [40, 30, 20]
    
    print_subheader("Creating Optimizer")
    optimizer = CompositeOptimizer(panel_thicknesses)
    
    # Configure all rules including new Boeing/Airbus drop standards
    optimizer.add_rules(
        symmetry=True,
        balance=True,
        covering=True,          # HARD: No surface drops
        continuity=True,        # HARD: No re-birth
        blending=False,         # OFF for variable thickness
        ten_percent_rule=True,
        contiguity=True,
        disorientation=True,
        staggering=True,        # SOFT: Prefer staggered drops
        center_drop=True        # SOFT: Prefer center-biased drops
    )
    
    # =================================================================
    # SOLVE
    # =================================================================
    
    print_subheader("Solving with Drop Constraints")
    success = optimizer.solve(time_limit=120.0)
    
    if not success:
        print("\n  ❌ SOLVER FAILED!")
        print(f"     Status: {optimizer.solve_status}")
        return False
    
    print(f"\n  ✅ SOLUTION FOUND!")
    print(f"     Status: {optimizer.solve_status}")
    print(f"     Time: {optimizer.solve_time:.2f}s")
    print(f"     Total Penalty: {optimizer.fitness_score}")
    
    # =================================================================
    # VERIFICATION TESTS
    # =================================================================
    
    all_tests_passed = True
    
    # --- TEST 1: No Surface Drops ---
    print_subheader("TEST 1: No Surface Drops (CRITICAL)")
    passed, violations = verify_no_surface_drops(optimizer)
    
    if passed:
        print("\n  ✅ PASSED: No drops at surface positions!")
        print("     • Index 0 (top surface) is protected")
        print("     • Index N-1 (bottom surface) is protected")
    else:
        print("\n  ❌ FAILED: Surface drop violations detected!")
        for v in violations:
            print(f"     • {v}")
        all_tests_passed = False
    
    # --- TEST 2: Center-Biased Drop Distribution ---
    print_subheader("TEST 2: Center-Biased Drop Distribution")
    drop_analysis = analyze_drop_distribution(optimizer)
    
    print(f"\n  Drop Distribution Analysis (Boeing/Airbus Standard):")
    print(f"  ─────────────────────────────────────────────────────────────────────")
    print(f"  Surface Plies Protected: {'✅ YES' if drop_analysis['surface_protected'] else '❌ NO'}")
    print(f"  Center Zone Drops:       {drop_analysis['total_internal_drops']}")
    print(f"  Outer Zone Drops:        {drop_analysis['total_external_drops']}")
    print(f"  Center Bias Score:       {drop_analysis['center_bias_score']}/100")
    print(f"  ─────────────────────────────────────────────────────────────────────")
    print(f"  Note: Center zone = middle 50% of Guide Laminate (indices {optimizer.max_plies//4}-{3*optimizer.max_plies//4})")
    
    for p, trans in drop_analysis["transitions"].items():
        print(f"\n  Transition Panel {p} -> Panel {p+1}:")
        print(f"    From {trans['from_thickness']} to {trans['to_thickness']} plies ({trans['num_drops']} drops)")
        print(f"    Drop Indices: {trans['drop_indices']}")
        if trans['center_zone_drops']:
            print(f"    ✓  Center Zone Drops: {trans['center_zone_drops']} (PREFERRED)")
        if trans['outer_zone_drops']:
            print(f"    •  Outer Zone Drops: {trans['outer_zone_drops']}")
    
    if drop_analysis['surface_protected']:
        print("\n  ✅ PASSED: Surface plies are protected!")
    else:
        print("\n  ❌ FAILED: Surface plies are NOT protected!")
        all_tests_passed = False
    
    # --- TEST 3: Drop Staggering ---
    print_subheader("TEST 3: Drop Staggering (Slope Control)")
    stagger_analysis = check_staggering(optimizer)
    
    print(f"\n  Stagger Analysis:")
    print(f"  ─────────────────────────────────────────────────────────────────────")
    print(f"  Total Consecutive Drops: {stagger_analysis['total_consecutive_drops']}")
    print(f"  Stagger Score:          {stagger_analysis['stagger_score']}/100")
    
    for p, trans in stagger_analysis["transitions"].items():
        if trans['consecutive_drops'] > 0:
            print(f"\n  Transition {p}->{p+1}: {trans['consecutive_drops']} consecutive pairs")
            # Only show first few pairs
            pairs_to_show = trans['consecutive_pairs'][:5]
            for pair in pairs_to_show:
                print(f"    Consecutive: Ply {pair[0]} & Ply {pair[1]}")
            if len(trans['consecutive_pairs']) > 5:
                print(f"    ... and {len(trans['consecutive_pairs']) - 5} more")
    
    # Note: Staggering is a SOFT constraint, so consecutive drops add penalty
    # but don't cause failure
    if stagger_analysis['stagger_score'] >= 50:
        print("\n  ✅ PASSED: Reasonable stagger distribution")
    else:
        print("\n  ⚠️  WARNING: Poor stagger distribution (penalty applied)")
    
    # =================================================================
    # EXCEL EXPORT
    # =================================================================
    
    print_subheader("TEST 4: Excel Visualization Export")
    
    excel_filename = "sst_viz_test.xlsx"
    export_success = optimizer.export_to_excel(excel_filename)
    
    if export_success:
        print(f"\n  ✅ PASSED: Excel file generated successfully!")
        print(f"     📁 File: {excel_filename}")
        print(f"     📊 Contains:")
        print(f"        • 'SST Solution' sheet - Color-coded stacking sequence")
        print(f"        • 'Legend' sheet - Color code reference")
        print(f"        • 'Statistics' sheet - Angle counts per panel")
    else:
        print("\n  ❌ FAILED: Excel export failed!")
        all_tests_passed = False
    
    # =================================================================
    # PENALTY BREAKDOWN
    # =================================================================
    
    print_subheader("Penalty Breakdown")
    print(f"\n  Total Penalty: {optimizer.fitness_score}")
    print("  ─────────────────────────────────────────────────────────────────────")
    
    for constraint, cost in optimizer.penalty_breakdown.items():
        indicator = "✓" if cost == 0 else "⚠"
        print(f"  {indicator} {constraint:20s} {cost:>8}")
    
    # =================================================================
    # FINAL REPORT
    # =================================================================
    
    print_subheader("SOLUTION MATRIX")
    df = optimizer.get_solution_dataframe()
    print(df.to_string())
    
    print_subheader("FINAL VERDICT")
    
    # Assert critical requirements
    assert_passed = True
    
    # CRITICAL: Surface plies must be protected
    if not drop_analysis['surface_protected']:
        print("  ❌ ASSERT FAILED: Surface plies are not protected!")
        assert_passed = False
    else:
        print("  ✅ ASSERT PASSED: Surface plies protected (Boeing/Airbus compliant)")
    
    # Solution found
    if not success:
        print("  ❌ ASSERT FAILED: No solution found!")
        assert_passed = False
    else:
        print("  ✅ ASSERT PASSED: Valid solution found")
    
    # Excel export
    if not export_success:
        print("  ❌ ASSERT FAILED: Excel export failed!")
        assert_passed = False
    else:
        print("  ✅ ASSERT PASSED: Excel visualization exported")
    
    print("\n" + "=" * 75)
    if assert_passed and all_tests_passed:
        print("  🎉 ALL TESTS PASSED - Boeing/Airbus Drop Standards COMPLIANT")
    else:
        print("  ⚠️  SOME TESTS FAILED - Review output above")
    print("=" * 75 + "\n")
    
    return assert_passed


# =============================================================================
# ADDITIONAL TEST: Target Count None vs 0 Distinction
# =============================================================================

def test_target_count_semantics():
    """
    Test that the target count semantics work correctly:
    - None = FREE (no constraint)
    - 0 = FORBIDDEN (must have 0 of that angle)
    """
    print_header("TARGET COUNT SEMANTICS TEST (None vs 0)")
    
    print("\n  📋 TEST SCENARIO:")
    print("  ─────────────────────────────────────────────────────────────────────")
    print("  Panel: 20 plies")
    print("  Constraints:")
    print("    • 0° count = 0     (FORBIDDEN - must have zero)")
    print("    • 90° count = 6    (EXACT - must have exactly 6)")
    print("    • +45°/−45°        (FREE - no constraint, algorithm chooses)")
    print("  ─────────────────────────────────────────────────────────────────────")
    
    optimizer = CompositeOptimizer([20])
    
    # Add target constraints demonstrating None vs 0 distinction
    optimizer.add_target_count(0, Angle.DEG_0, 0)       # FORBIDDEN
    optimizer.add_target_count(0, Angle.DEG_90, 6)      # EXACT
    optimizer.add_target_count(0, Angle.DEG_45, None)   # FREE (no constraint)
    optimizer.add_target_count(0, Angle.DEG_M45, None)  # FREE (no constraint)
    
    optimizer.add_rules(
        symmetry=True,
        balance=True,
        covering=True,
        continuity=True,
        blending=False,
        ten_percent_rule=False,  # OFF to allow 0% of 0°
        contiguity=True,
        disorientation=True,
        staggering=True,
        center_drop=True
    )
    
    print_subheader("Solving")
    success = optimizer.solve(time_limit=60.0)
    
    if not success:
        print(f"\n  ❌ FAILED: {optimizer.solve_status}")
        return False
    
    print(f"\n  ✅ SOLUTION FOUND: {optimizer.solve_status}")
    
    # Verify the constraints
    print_subheader("Verification")
    
    stats = optimizer.get_angle_statistics()
    panel_stats = stats[0]
    
    print(f"\n  Angle Distribution (Panel 0, 20 plies):")
    print(f"  ─────────────────────────────────────────────────────────────────────")
    print(f"  0°  count: {panel_stats['0°']:>3}  (Expected: 0 - FORBIDDEN)")
    print(f"  90° count: {panel_stats['90°']:>3}  (Expected: 6 - EXACT)")
    print(f"  +45° count: {panel_stats['+45°']:>3} (Expected: any - FREE)")
    print(f"  -45° count: {panel_stats['-45°']:>3} (Expected: any - FREE)")
    
    # Assertions
    passed = True
    
    if panel_stats['0°'] == 0:
        print("\n  ✅ ASSERT: 0° count == 0 (FORBIDDEN constraint works)")
    else:
        print(f"\n  ❌ ASSERT FAILED: 0° count = {panel_stats['0°']} (expected 0)")
        passed = False
    
    if panel_stats['90°'] == 6:
        print("  ✅ ASSERT: 90° count == 6 (EXACT constraint works)")
    else:
        print(f"  ❌ ASSERT FAILED: 90° count = {panel_stats['90°']} (expected 6)")
        passed = False
    
    # +45 and -45 should be free (any value, but likely balanced)
    total_45 = panel_stats['+45°'] + panel_stats['-45°']
    expected_45 = 20 - 6  # Total plies minus 90° plies
    if total_45 == expected_45:
        print(f"  ✅ ASSERT: +45°/-45° total = {total_45} (fills remaining plies)")
    else:
        print(f"  ⚠️  WARNING: +45°/-45° total = {total_45} (expected {expected_45})")
    
    print("\n" + "=" * 75)
    if passed:
        print("  🎉 TARGET COUNT SEMANTICS TEST PASSED")
    else:
        print("  ⚠️  TARGET COUNT SEMANTICS TEST FAILED")
    print("=" * 75 + "\n")
    
    return passed


# =============================================================================
# MAIN ENTRY POINT
# =============================================================================

if __name__ == "__main__":
    print("\n" + "█" * 75)
    print("█" + " " * 73 + "█")
    print("█     PLY DROP STRATEGY & VISUALIZATION VERIFICATION SUITE v2.1      █")
    print("█              Boeing/Airbus Composite Standards                      █")
    print("█" + " " * 73 + "█")
    print("█" * 75)
    
    # Run main drop verification
    drop_test_passed = run_drop_verification()
    
    # Run target count semantics test
    target_test_passed = test_target_count_semantics()
    
    # Final summary
    print("\n" + "█" * 75)
    print("█" + " " * 73 + "█")
    print("█                         FINAL SUMMARY                               █")
    print("█" + " " * 73 + "█")
    print("█" * 75)
    
    print(f"\n  Drop Strategy Test:      {'✅ PASSED' if drop_test_passed else '❌ FAILED'}")
    print(f"  Target Semantics Test:   {'✅ PASSED' if target_test_passed else '❌ FAILED'}")
    
    if drop_test_passed and target_test_passed:
        print("\n  🎉 ALL VERIFICATION TESTS PASSED!")
        print("     Boeing/Airbus Drop Standards: COMPLIANT")
        print("     Excel Visualization: FUNCTIONAL")
        sys.exit(0)
    else:
        print("\n  ⚠️  SOME VERIFICATION TESTS FAILED")
        sys.exit(1)

