"""
Phase 10 Integration Test - Visual Matrix Designer

Tests the enhanced validation logic and integration with main application.

Author: Boeing Composite Optimizer Team
"""

import numpy as np
from core.matrix_model import (
    MatrixBlueprint,
    check_ply_continuity,
    check_panel_target_constraints,
    LOCKED_0, LOCKED_90, LOCKED_45, FORCED_EMPTY, FREE
)


def test_physical_continuity_validation():
    """Test the physical continuity rule (no floating plies)."""
    print("\n" + "=" * 70)
    print("TEST 1: Physical Continuity Validation")
    print("=" * 70)

    # Create a blueprint
    blueprint = MatrixBlueprint(20, 5)

    # Test 1a: Valid - same orientation across panels
    print("\n1a. Testing VALID case - same orientation across panels:")
    blueprint.grid[0, 0] = LOCKED_0
    blueprint.grid[0, 1] = LOCKED_0
    blueprint.grid[0, 2] = LOCKED_0

    is_valid, error_msg = blueprint.validate()
    print(f"   Result: {'✓ PASSED' if is_valid else '✖ FAILED'}")
    if not is_valid:
        print(f"   Error: {error_msg}")

    # Test 1b: Invalid - discontinuous orientation
    print("\n1b. Testing INVALID case - discontinuous orientation:")
    blueprint.reset()
    blueprint.grid[5, 0] = LOCKED_0   # 0° in panel 0
    blueprint.grid[5, 1] = LOCKED_90  # 90° in panel 1 (VIOLATION!)

    is_valid, error_msg = blueprint.validate()
    print(f"   Result: {'✖ FAILED (Expected)' if not is_valid else '✓ PASSED (Unexpected)'}")
    if not is_valid:
        print(f"   Error: {error_msg}")

    # Test 1c: Valid - drop allows discontinuity
    print("\n1c. Testing VALID case - drop allows discontinuity:")
    blueprint.reset()
    blueprint.grid[5, 0] = LOCKED_0
    blueprint.grid[5, 1] = FORCED_EMPTY  # Dropped
    blueprint.grid[5, 2] = LOCKED_90     # Can be different after drop

    is_valid, error_msg = blueprint.validate()
    print(f"   Result: {'✓ PASSED' if is_valid else '✖ FAILED'}")
    if not is_valid:
        print(f"   Error: {error_msg}")


def test_target_constraint_validation():
    """Test the numeric consistency rule (target constraints)."""
    print("\n" + "=" * 70)
    print("TEST 2: Target Constraint Validation")
    print("=" * 70)

    # Create a blueprint
    blueprint = MatrixBlueprint(50, 5)

    # Test 2a: Valid - within target
    print("\n2a. Testing VALID case - locked cells within target:")
    # Lock 5 cells of 0° in panel 0
    blueprint.grid[0:5, 0] = LOCKED_0
    # Set target to 10 (within limit)
    blueprint.target_counts[(0, 0)] = 10

    is_valid, error_msg = blueprint.validate()
    print(f"   Locked: 5, Target: 10")
    print(f"   Result: {'✓ PASSED' if is_valid else '✖ FAILED'}")
    if not is_valid:
        print(f"   Error: {error_msg}")

    # Test 2b: Invalid - exceeds target
    print("\n2b. Testing INVALID case - locked cells exceed target:")
    # Lock 15 cells of 90° in panel 1
    blueprint.grid[0:15, 1] = LOCKED_90
    # Set target to 10 (exceeded!)
    blueprint.target_counts[(1, 1)] = 10

    is_valid, error_msg = blueprint.validate()
    print(f"   Locked: 15, Target: 10")
    print(f"   Result: {'✖ FAILED (Expected)' if not is_valid else '✓ PASSED (Unexpected)'}")
    if not is_valid:
        print(f"   Error: {error_msg}")

    # Test 2c: Valid - no target set (no constraint)
    print("\n2c. Testing VALID case - no target constraint:")
    blueprint.reset()
    # Lock many cells but no target set
    blueprint.grid[0:30, 2] = LOCKED_45

    is_valid, error_msg = blueprint.validate()
    print(f"   Locked: 30, Target: Not set (no limit)")
    print(f"   Result: {'✓ PASSED' if is_valid else '✖ FAILED'}")
    if not is_valid:
        print(f"   Error: {error_msg}")


def test_combined_validation():
    """Test combination of multiple validation rules."""
    print("\n" + "=" * 70)
    print("TEST 3: Combined Validation")
    print("=" * 70)

    blueprint = MatrixBlueprint(30, 4)

    # Create a complex scenario
    print("\nCreating complex scenario:")
    print("  - Row 0: 0° across all panels (valid continuity)")
    print("  - Row 5: 0° in P0, EMPTY in P1, 90° in P2-P3 (valid with drop)")
    print("  - Panel 0: Lock 10x 0°, set target to 8 (exceeds target)")

    blueprint.grid[0, :] = LOCKED_0      # Valid continuity
    blueprint.grid[5, 0] = LOCKED_0
    blueprint.grid[5, 1] = FORCED_EMPTY
    blueprint.grid[5, 2:4] = LOCKED_90   # Valid after drop
    blueprint.grid[0:10, 0] = LOCKED_0   # 10 locked cells
    blueprint.target_counts[(0, 0)] = 8   # Target 8 (violation!)

    is_valid, error_msg = blueprint.validate()
    print(f"\nValidation Result: {'✖ FAILED (Expected)' if not is_valid else '✓ PASSED (Unexpected)'}")
    if not is_valid:
        print(f"Error Message:\n{error_msg}")


def test_performance():
    """Test performance with large grids."""
    print("\n" + "=" * 70)
    print("TEST 4: Performance Test (200×100 = 20,000 cells)")
    print("=" * 70)

    import time

    # Create large blueprint
    blueprint = MatrixBlueprint(200, 100)

    # Fill with complex pattern
    print("\nCreating complex pattern:")
    for i in range(0, 200, 4):
        blueprint.grid[i, :] = LOCKED_0
        blueprint.grid[i+1, :] = LOCKED_90
        blueprint.grid[i+2, :] = LOCKED_45
        blueprint.grid[i+3, :] = FORCED_EMPTY

    # Add some target constraints
    for panel_idx in range(10):
        blueprint.target_counts[(panel_idx, 0)] = 60
        blueprint.target_counts[(panel_idx, 1)] = 60

    # Time validation
    start = time.time()
    iterations = 100
    for _ in range(iterations):
        is_valid, error_msg = blueprint.validate()
    elapsed = (time.time() - start) / iterations * 1000

    print(f"\nValidation Performance:")
    print(f"  - Grid size: 200×100 = 20,000 cells")
    print(f"  - Average time: {elapsed:.3f} ms")
    print(f"  - Target: < 50 ms")
    print(f"  - Status: {'✓ PASSED' if elapsed < 50 else '✖ FAILED'}")
    print(f"  - Result: {'✓ VALID' if is_valid else f'✖ INVALID: {error_msg}'}")


def test_statistics():
    """Test statistics calculation with target constraints."""
    print("\n" + "=" * 70)
    print("TEST 5: Statistics Calculation")
    print("=" * 70)

    blueprint = MatrixBlueprint(50, 10)

    # Create varied pattern
    blueprint.grid[0:10, 0:5] = LOCKED_0
    blueprint.grid[10:20, 0:5] = LOCKED_90
    blueprint.grid[20:30, 5:10] = LOCKED_45
    blueprint.grid[30:40, 5:10] = FORCED_EMPTY

    # Add target constraints
    blueprint.target_counts[(0, 0)] = 15
    blueprint.target_counts[(1, 1)] = 20

    stats = blueprint.get_statistics()

    print("\nStatistics:")
    print(f"  - Total cells: {stats['total_cells']}")
    print(f"  - Locked cells: {stats['locked_cells']} ({stats['percent_locked']:.1f}%)")
    print(f"  - Free cells: {stats['free_cells']}")
    print(f"  - Empty cells: {stats['empty_cells']}")
    print(f"  - Orientations:")
    for angle, count in stats['orientation_counts'].items():
        if count > 0:
            print(f"    * {angle}: {count} plies")
    print(f"\n  - Target constraints: {len(blueprint.target_counts)} defined")


def main():
    """Run all integration tests."""
    print("=" * 70)
    print("PHASE 10 INTEGRATION TEST - VISUAL MATRIX DESIGNER")
    print("Boeing Composite Optimizer - Engineering Physics Validation")
    print("=" * 70)

    test_physical_continuity_validation()
    test_target_constraint_validation()
    test_combined_validation()
    test_performance()
    test_statistics()

    print("\n" + "=" * 70)
    print("ALL TESTS COMPLETE")
    print("=" * 70 + "\n")


if __name__ == '__main__':
    main()
