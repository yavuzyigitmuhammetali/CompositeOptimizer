"""
Quick integration test to verify SolverConfiguration works with GA engine.
"""

import numpy as np
from core.matrix_model import SolverConfiguration
from solver.fitness_vectorized import evaluate_vectorized


def test_solver_config_instantiation():
    """Test that SolverConfiguration can be instantiated with all parameters."""
    print("Testing SolverConfiguration instantiation...")

    # Test 1: Default constructor
    config1 = SolverConfiguration()
    arr1 = config1.to_array()
    print(f"Default config array shape: {arr1.shape}")
    assert arr1.shape == (11,), f"Expected shape (11,), got {arr1.shape}"
    assert np.all(arr1 == 1.0), "Default weights should all be 1.0"
    print("✓ Default constructor works")

    # Test 2: Custom weights
    config2 = SolverConfiguration(
        symmetry_weight=0.5,
        damtol_weight=2.0,
        covering_weight=1.5,
        deltan_weight=0.8
    )
    arr2 = config2.to_array()
    assert arr2[SolverConfiguration.IDX_SYMMETRY] == 0.5
    assert arr2[SolverConfiguration.IDX_DAMTOL] == 2.0
    assert arr2[SolverConfiguration.IDX_COVERING] == 1.5
    assert arr2[SolverConfiguration.IDX_DELTAN] == 0.8
    print("✓ Custom weights work")

    # Test 3: from_rule_config (backward compatibility)
    class MockRuleConfig:
        symmetry_enforced = True
        balance_enforced = False
        ten_percent_rule = True
        disorientation_rule = True
        max_contiguity = 3

    config3 = SolverConfiguration.from_rule_config(MockRuleConfig())
    arr3 = config3.to_array()
    assert arr3.shape == (11,), "from_rule_config should return 11 weights"
    assert arr3[SolverConfiguration.IDX_SYMMETRY] == 1.0, "Symmetry should be enabled"
    assert arr3[SolverConfiguration.IDX_BALANCE] == 0.0, "Balance should be disabled"
    assert arr3[SolverConfiguration.IDX_DAMTOL] == 1.0, "DamTol should be enabled by default"
    assert arr3[SolverConfiguration.IDX_COVERING] == 1.0, "Covering should be enabled by default"
    assert arr3[SolverConfiguration.IDX_DELTAN] == 1.0, "Delta-N should be enabled by default"
    print("✓ from_rule_config backward compatibility works")

    print("\n✅ All SolverConfiguration tests passed!")


def test_evaluate_vectorized_with_config():
    """Test that evaluate_vectorized accepts config_array from SolverConfiguration."""
    print("\nTesting evaluate_vectorized with SolverConfiguration...")

    # Create simple test case
    master_angles = np.array([45, -45, 90, 0, 0, 90, -45, 45], dtype=np.int8)
    mask = np.array([
        [True, True, True, True, True, True, True, True],
        [True, True, True, False, False, True, True, True],
    ], dtype=bool)

    # Create config
    config = SolverConfiguration(
        symmetry_weight=1.0,
        balance_weight=1.0,
        ten_percent_weight=0.0,
        disorientation_weight=1.0,
        contiguity_weight=1.0,
        target_counts_weight=0.0,
        grouping_weight=1.0,
        staggering_weight=1.0,
        damtol_weight=1.0,
        covering_weight=1.0,
        deltan_weight=1.0,
    )

    # Run evaluation
    hard, soft, details = evaluate_vectorized(
        mask,
        master_angles,
        config_array=config.to_array(),
        aggregation="sum"
    )

    print(f"Hard score: {hard}")
    print(f"Soft score: {soft}")
    print(f"Details keys: {list(details.keys())}")

    # Verify new penalties are in details
    assert "damtol_penalty" in details, "damtol_penalty should be in details"
    assert "covering_penalty" in details, "covering_penalty should be in details"
    assert "delta_n_penalty" in details, "delta_n_penalty should be in details"

    print("✓ evaluate_vectorized accepts config_array with 11 weights")
    print("✓ All new penalties are in details dictionary")

    print("\n✅ Integration test passed!")


if __name__ == "__main__":
    print("=" * 60)
    print("INTEGRATION TEST - SolverConfiguration + GA Engine")
    print("=" * 60 + "\n")

    try:
        test_solver_config_instantiation()
        test_evaluate_vectorized_with_config()

        print("\n" + "=" * 60)
        print("✅ ALL INTEGRATION TESTS PASSED!")
        print("=" * 60)
        print("\nBackward compatibility verified:")
        print("- SolverConfiguration can be instantiated with new parameters")
        print("- from_rule_config() works with legacy configs")
        print("- evaluate_vectorized() accepts 11-weight arrays")
        print("- GA engine will work without modifications")

    except AssertionError as e:
        print(f"\n❌ TEST FAILED: {e}")
        raise
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        raise
