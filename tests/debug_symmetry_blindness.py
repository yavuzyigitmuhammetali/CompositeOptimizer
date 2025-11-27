#!/usr/bin/env python3
"""
CRITICAL BUG VERIFICATION - Symmetry "False Positive"

Demonstrates that the current fitness evaluation reports NO symmetry penalty
even when physical panels are asymmetric due to asymmetric drop topology.

Bug: _master_symmetry_penalty only checks master sequence, not physical panels.

Expected Behavior:
- Symmetric master + Asymmetric drops = Asymmetric panels = PENALTY
- Current Behavior: Reports ZERO penalty (FALSE POSITIVE)
"""

import numpy as np
from solver.fitness_vectorized import evaluate_vectorized, _compact_panels


def test_case_1_obvious_asymmetry():
    """
    Test Case 1: Perfectly Symmetric Master + Asymmetric Drops

    Master:  [0, 45, -45, 90, 90, -45, 45, 0]  (SYMMETRIC)
    Drop topology: Drop index 1, Keep index 6
    Result:  [0, -45, 90, 90, -45, 45, 0]     (ASYMMETRIC!)

    Expected: Symmetry penalty > 0
    """
    print("\n" + "=" * 70)
    print("TEST CASE 1: Symmetric Master + Asymmetric Drops")
    print("=" * 70)

    # Perfectly symmetric master sequence
    master_angles = np.array([0, 45, -45, 90, 90, -45, 45, 0], dtype=np.int8)
    print(f"Master sequence: {master_angles.tolist()}")
    print(f"Master is symmetric: {np.array_equal(master_angles, master_angles[::-1])}")

    # Asymmetric drop mask: Drop index 1 (45°), Keep index 6 (45°)
    mask = np.array([
        [True, False, True, True, True, True, True, True]  # Panel 0: Drops index 1
    ], dtype=bool)

    print(f"\nDrop mask: {mask[0].tolist()}")
    print(f"Dropped indices: {np.where(~mask[0])[0].tolist()}")

    # Compact to see physical result
    compacted, valid_mask, counts = _compact_panels(mask, master_angles)
    physical_panel = compacted[0, :counts[0]]

    print(f"\nPhysical panel (after drops): {physical_panel.tolist()}")
    print(f"Physical panel is symmetric: {np.array_equal(physical_panel, physical_panel[::-1])}")
    print(f"^-- THIS IS FALSE! Panel is ASYMMETRIC!")

    # Evaluate fitness
    hard, soft, details = evaluate_vectorized(
        mask,
        master_angles,
        config_array=np.array([1.0, 0, 0, 0, 0, 0, 0, 0], dtype=np.float64)  # Only symmetry enabled
    )

    symmetry_penalty = details.get('symmetry_penalty', 0)

    print(f"\n{'='*70}")
    print(f"CURRENT BEHAVIOR:")
    print(f"  Hard Score: {hard}")
    print(f"  Symmetry Penalty: {symmetry_penalty}")
    print(f"{'='*70}")

    if symmetry_penalty == 0:
        print(f"🔴 BUG CONFIRMED: Optimizer reports NO penalty for asymmetric panel!")
        print(f"   This is a FALSE POSITIVE - physical panel is asymmetric.")
        return False
    else:
        print(f"✅ CORRECT: Optimizer detected asymmetry.")
        return True


def test_case_2_multiple_drops():
    """
    Test Case 2: Multiple Asymmetric Drops

    Master:  [0, 90, 45, -45, -45, 45, 90, 0]  (SYMMETRIC)
    Drops: Remove indices 1 and 6 (both 90°) - looks symmetric?
           But panel ends up with different counts on each side
    """
    print("\n" + "=" * 70)
    print("TEST CASE 2: Multiple Asymmetric Drops")
    print("=" * 70)

    master_angles = np.array([0, 90, 45, -45, -45, 45, 90, 0], dtype=np.int8)
    print(f"Master sequence: {master_angles.tolist()}")
    print(f"Master is symmetric: {np.array_equal(master_angles, master_angles[::-1])}")

    # Drop both 90° plies (indices 1 and 6)
    mask = np.array([
        [True, False, True, True, True, True, False, True]
    ], dtype=bool)

    print(f"\nDrop mask: {mask[0].tolist()}")
    print(f"Dropped indices: {np.where(~mask[0])[0].tolist()}")

    compacted, valid_mask, counts = _compact_panels(mask, master_angles)
    physical_panel = compacted[0, :counts[0]]

    print(f"\nPhysical panel: {physical_panel.tolist()}")
    print(f"Physical is symmetric: {np.array_equal(physical_panel, physical_panel[::-1])}")

    # Evaluate fitness
    hard, soft, details = evaluate_vectorized(
        mask,
        master_angles,
        config_array=np.array([1.0, 0, 0, 0, 0, 0, 0, 0], dtype=np.float64)
    )

    symmetry_penalty = details.get('symmetry_penalty', 0)

    print(f"\n{'='*70}")
    print(f"CURRENT BEHAVIOR:")
    print(f"  Hard Score: {hard}")
    print(f"  Symmetry Penalty: {symmetry_penalty}")
    print(f"{'='*70}")

    if symmetry_penalty == 0:
        print(f"🔴 BUG: No penalty despite checking only master sequence")
        return False
    else:
        print(f"✅ CORRECT: Penalty detected")
        return True


def test_case_3_correct_symmetric():
    """
    Test Case 3: TRUE Symmetry (Control)

    Master:  [0, 45, -45, 90, 90, -45, 45, 0]  (SYMMETRIC)
    Drops: Symmetric drops (indices 1 and 6 - mirror positions)
    Result: Should still be symmetric - NO PENALTY expected
    """
    print("\n" + "=" * 70)
    print("TEST CASE 3: TRUE Symmetry (Control - Should Pass)")
    print("=" * 70)

    master_angles = np.array([0, 45, -45, 90, 90, -45, 45, 0], dtype=np.int8)
    print(f"Master sequence: {master_angles.tolist()}")

    # Symmetric drops: indices 1 and 6 (mirror positions)
    mask = np.array([
        [True, False, True, True, True, True, False, True]
    ], dtype=bool)

    print(f"\nDrop mask: {mask[0].tolist()}")
    print(f"Dropped indices: {np.where(~mask[0])[0].tolist()} (mirror positions)")

    compacted, valid_mask, counts = _compact_panels(mask, master_angles)
    physical_panel = compacted[0, :counts[0]]

    print(f"\nPhysical panel: {physical_panel.tolist()}")
    print(f"Physical is symmetric: {np.array_equal(physical_panel, physical_panel[::-1])}")

    # Evaluate fitness
    hard, soft, details = evaluate_vectorized(
        mask,
        master_angles,
        config_array=np.array([1.0, 0, 0, 0, 0, 0, 0, 0], dtype=np.float64)
    )

    symmetry_penalty = details.get('symmetry_penalty', 0)

    print(f"\n{'='*70}")
    print(f"EXPECTED BEHAVIOR:")
    print(f"  Hard Score: {hard}")
    print(f"  Symmetry Penalty: {symmetry_penalty}")
    print(f"  (Should be 0 - truly symmetric)")
    print(f"{'='*70}")

    if symmetry_penalty == 0:
        print(f"✅ CORRECT: No penalty for truly symmetric panel")
        return True
    else:
        print(f"❌ INCORRECT: Penalty for symmetric panel (over-correction?)")
        return False


def main():
    """Run all test cases."""
    print("\n" + "=" * 70)
    print("SYMMETRY FALSE POSITIVE BUG - VERIFICATION SUITE")
    print("=" * 70)
    print("\nHypothesis: Current implementation only checks master sequence symmetry,")
    print("            ignoring asymmetric drop patterns that break physical symmetry.")

    results = []

    # Run tests
    results.append(("Test 1: Obvious Asymmetry", test_case_1_obvious_asymmetry()))
    results.append(("Test 2: Multiple Drops", test_case_2_multiple_drops()))
    results.append(("Test 3: True Symmetry (Control)", test_case_3_correct_symmetric()))

    # Summary
    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)

    for name, passed in results:
        status = "✅ PASS" if passed else "🔴 FAIL"
        print(f"{status}: {name}")

    bug_confirmed = not results[0][1] or not results[1][1]  # Test 1 or 2 failed
    control_passed = results[2][1]  # Test 3 passed

    print("\n" + "=" * 70)
    if bug_confirmed and control_passed:
        print("🔴 BUG CONFIRMED:")
        print("   - Optimizer fails to detect asymmetric panels (FALSE POSITIVE)")
        print("   - Control test shows symmetric detection would work")
        print("   - Root cause: Only checking master sequence, not physical panels")
        print("\n   RECOMMENDATION: Implement _panel_symmetry_penalty()")
    elif not bug_confirmed and control_passed:
        print("✅ BUG FIXED:")
        print("   - All asymmetric cases detected")
        print("   - Control test passes")
        print("   - Physical panel symmetry is now correctly evaluated")
    else:
        print("⚠️  UNEXPECTED RESULTS:")
        print("   - Review test implementation or fix")
    print("=" * 70)

    return 0 if (bug_confirmed and control_passed) else 1


if __name__ == "__main__":
    exit(main())
