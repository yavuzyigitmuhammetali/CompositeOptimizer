"""
Test Script for Audit Engine
=============================

This script tests the audit engine independently before UI integration.
Run this to verify the audit engine works correctly.

Usage:
    python test_audit_engine.py
"""

import numpy as np
import audit_engine


def create_test_sst_perfect():
    """Create a perfect SST that should pass all rules."""
    # 20 plies x 5 panels
    # Symmetric, balanced, no violations
    grid = np.array([
        [2, 2, 2, 2, 2],      # Row 0: +45° (OML)
        [3, 3, 3, 3, -2],     # Row 1: -45°
        [1, 1, 1, -2, -2],    # Row 2: 90°
        [0, 0, 0, -2, -2],    # Row 3: 0°
        [2, 2, -2, -2, -2],   # Row 4: +45°
        [3, 3, -2, -2, -2],   # Row 5: -45°
        [1, 1, 1, -2, -2],    # Row 6: 90°
        [0, 0, 0, -2, -2],    # Row 7: 0°
        [2, 2, -2, -2, -2],   # Row 8: +45°
        [3, 3, -2, -2, -2],   # Row 9: -45° (mid-plane)
        [3, 3, -2, -2, -2],   # Row 10: -45° (mirror)
        [2, 2, -2, -2, -2],   # Row 11: +45°
        [0, 0, 0, -2, -2],    # Row 12: 0°
        [1, 1, 1, -2, -2],    # Row 13: 90°
        [3, 3, -2, -2, -2],   # Row 14: -45°
        [2, 2, -2, -2, -2],   # Row 15: +45°
        [0, 0, 0, -2, -2],    # Row 16: 0°
        [1, 1, 1, -2, -2],    # Row 17: 90°
        [3, 3, 3, 3, -2],     # Row 18: -45°
        [2, 2, 2, 2, 2],      # Row 19: +45° (IML)
    ], dtype=np.int8)

    return grid


def create_test_sst_violations():
    """Create an SST with known violations for testing."""
    # This SST violates several rules:
    # - Not symmetric
    # - Not balanced
    # - Surface plies are 0° (damtol violation)
    # - Has contiguity violations
    grid = np.array([
        [0, 0, 0, 0, 0],      # Row 0: 0° (DAMTOL violation)
        [0, 0, 0, 0, -2],     # Row 1: 0° (Contiguity start)
        [0, 0, 0, -2, -2],    # Row 2: 0° (Contiguity)
        [0, 0, 0, -2, -2],    # Row 3: 0° (Contiguity - 4 in a row)
        [1, 1, -2, -2, -2],   # Row 4: 90° (Disorientation: 0->90)
        [2, 2, -2, -2, -2],   # Row 5: +45°
        [2, 2, -2, -2, -2],   # Row 6: +45° (Not balanced - no -45°)
        [1, 1, 1, -2, -2],    # Row 7: 90°
        [3, 3, -2, -2, -2],   # Row 8: -45°
        [0, 0, -2, -2, -2],   # Row 9: 0° (mid-plane)
        [1, 1, 1, 1, -2],     # Row 10: 90° (Not symmetric)
        [2, 2, -2, -2, -2],   # Row 11: +45°
        [0, 0, 0, -2, -2],    # Row 12: 0°
        [1, 1, 1, -2, -2],    # Row 13: 90°
        [3, 3, -2, -2, -2],   # Row 14: -45°
        [2, 2, -2, -2, -2],   # Row 15: +45°
        [0, 0, 0, -2, -2],    # Row 16: 0°
        [1, 1, 1, -2, -2],    # Row 17: 90°
        [3, 3, 3, 3, -2],     # Row 18: -45°
        [0, 0, 0, 0, 0],      # Row 19: 0° (DAMTOL violation)
    ], dtype=np.int8)

    return grid


def print_separator(char="=", width=80):
    """Print a separator line."""
    print(char * width)


def test_perfect_sst():
    """Test the audit engine with a perfect SST."""
    print_separator()
    print("TEST 1: PERFECT SST (Should pass most/all rules)")
    print_separator()
    print()

    grid = create_test_sst_perfect()
    print(f"Grid shape: {grid.shape}")
    print(f"Ply counts: 0°={np.sum(grid==0)}, 90°={np.sum(grid==1)}, "
          f"+45°={np.sum(grid==2)}, -45°={np.sum(grid==3)}, Drops={np.sum(grid==-2)}")
    print()

    # Run audit
    results = audit_engine.run_full_audit(grid)

    # Print results
    audit_engine.print_audit_report(results, verbose=False)
    print()


def test_violation_sst():
    """Test the audit engine with an SST containing violations."""
    print_separator()
    print("TEST 2: SST WITH VIOLATIONS (Should fail multiple rules)")
    print_separator()
    print()

    grid = create_test_sst_violations()
    print(f"Grid shape: {grid.shape}")
    print(f"Ply counts: 0°={np.sum(grid==0)}, 90°={np.sum(grid==1)}, "
          f"+45°={np.sum(grid==2)}, -45°={np.sum(grid==3)}, Drops={np.sum(grid==-2)}")
    print()

    # Run audit
    results = audit_engine.run_full_audit(grid)

    # Print results
    audit_engine.print_audit_report(results, verbose=True)
    print()


def test_individual_rules():
    """Test individual rules to verify they work correctly."""
    print_separator()
    print("TEST 3: INDIVIDUAL RULE TESTING")
    print_separator()
    print()

    grid = create_test_sst_violations()
    auditor = audit_engine.SSTAuditor(grid)

    print("Testing Symmetry Rule:")
    result = auditor._check_symmetry()
    print(f"  Score: {result.score:.2f}/100")
    print(f"  Passed: {result.passed}")
    print(f"  Details: {result.details[:3]}")  # First 3 details
    print()

    print("Testing Balance Rule:")
    result = auditor._check_balance()
    print(f"  Score: {result.score:.2f}/100")
    print(f"  Passed: {result.passed}")
    print(f"  Details: {result.details[:3]}")
    print()

    print("Testing Damage Tolerance Rule:")
    result = auditor._check_damage_tolerance()
    print(f"  Score: {result.score:.2f}/100")
    print(f"  Passed: {result.passed}")
    print(f"  Details: {result.details[:3]}")
    print()


def test_edge_cases():
    """Test edge cases."""
    print_separator()
    print("TEST 4: EDGE CASES")
    print_separator()
    print()

    # Test 1: Single panel
    print("Test 4.1: Single Panel SST")
    grid = np.array([
        [2], [3], [0], [1], [0], [1], [3], [2]
    ], dtype=np.int8)
    results = audit_engine.run_full_audit(grid)
    print(f"  Overall Score: {results['summary']['average_score']:.2f}/100")
    print(f"  Status: {'PASSED' if results['passed'] else 'FAILED'}")
    print()

    # Test 2: Thin laminate (8 plies)
    print("Test 4.2: Thin Laminate (8 plies)")
    grid = np.array([
        [2, 2, 2],
        [3, 3, -2],
        [0, 0, -2],
        [1, 1, -2],
        [1, 1, -2],
        [0, 0, -2],
        [3, 3, -2],
        [2, 2, 2],
    ], dtype=np.int8)
    results = audit_engine.run_full_audit(grid)
    print(f"  Overall Score: {results['summary']['average_score']:.2f}/100")
    print(f"  Status: {'PASSED' if results['passed'] else 'FAILED'}")
    print()

    # Test 3: Many panels (stress test)
    print("Test 4.3: Many Panels (10 panels)")
    grid = create_test_sst_perfect()
    # Extend to 10 panels
    grid = np.hstack([grid, np.full((grid.shape[0], 5), -2, dtype=np.int8)])
    results = audit_engine.run_full_audit(grid)
    print(f"  Grid shape: {grid.shape}")
    print(f"  Overall Score: {results['summary']['average_score']:.2f}/100")
    print(f"  Status: {'PASSED' if results['passed'] else 'FAILED'}")
    print()


def main():
    """Main test runner."""
    print()
    print_separator("=")
    print("AUDIT ENGINE TEST SUITE")
    print_separator("=")
    print()

    try:
        test_perfect_sst()
        test_violation_sst()
        test_individual_rules()
        test_edge_cases()

        print_separator("=")
        print("ALL TESTS COMPLETED SUCCESSFULLY")
        print_separator("=")
        print()

    except Exception as e:
        print()
        print_separator("=")
        print(f"TEST FAILED WITH ERROR: {str(e)}")
        print_separator("=")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
