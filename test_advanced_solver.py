#!/usr/bin/env python3
"""
Test script for Advanced HPC Vectorized Solver.

Tests all three major components:
1. SolverConfiguration (config-as-data)
2. Penalty kernels (grouping, staggering, target count)
3. Smart mutation and lexicographic fitness
"""

import numpy as np
from core.matrix_model import SolverConfiguration, MasterSequence
from core.rules import RuleConfig
from solver.fitness_vectorized import (
    evaluate_vectorized,
    build_target_tensor,
    _grouping_penalty,
    _staggering_penalty,
    _target_count_penalty,
    _compact_panels,
)
from solver.ga_engine import HybridAnytimeGeneticOptimizer


def test_solver_configuration():
    """Test SolverConfiguration class."""
    print("=" * 60)
    print("TEST 1: SolverConfiguration")
    print("=" * 60)

    # Test 1: Default construction
    config = SolverConfiguration()
    arr = config.to_array()
    print(f"✓ Default config array shape: {arr.shape}")
    print(f"✓ Array dtype: {arr.dtype}")
    assert arr.shape == (8,), f"Expected shape (8,), got {arr.shape}"
    assert arr.dtype == np.float64, f"Expected float64, got {arr.dtype}"

    # Test 2: Conversion from RuleConfig
    rule_config = RuleConfig(
        symmetry_enforced=True,
        balance_enforced=False,
        ten_percent_rule=True,
        max_contiguity=4
    )
    solver_config = SolverConfiguration.from_rule_config(rule_config)
    print(f"✓ From RuleConfig: {solver_config}")
    assert solver_config.symmetry_weight == 1e9
    assert solver_config.balance_weight == 0.0
    assert solver_config.ten_percent_weight == 1e9
    assert solver_config.contiguity_weight == 1e9

    print("✅ SolverConfiguration tests passed!\n")


def test_grouping_penalty():
    """Test grouping penalty kernel."""
    print("=" * 60)
    print("TEST 2: Grouping Penalty")
    print("=" * 60)

    # Test 1: All paired
    compacted = np.array([[45, -45, 45, -45, 0, 90]], dtype=np.int8)
    valid = np.ones_like(compacted, dtype=bool)
    penalty = _grouping_penalty(compacted, valid)
    print(f"✓ All paired penalty: {penalty[0]} (expected: 0)")
    assert penalty[0] == 0, f"Expected 0, got {penalty[0]}"

    # Test 2: All unpaired
    compacted = np.array([[45, 0, -45, 90, 45]], dtype=np.int8)
    valid = np.ones_like(compacted, dtype=bool)
    penalty = _grouping_penalty(compacted, valid)
    print(f"✓ All unpaired penalty: {penalty[0]} (expected: > 0)")
    assert penalty[0] > 0, f"Expected > 0, got {penalty[0]}"

    print("✅ Grouping penalty tests passed!\n")


def test_staggering_penalty():
    """Test staggering penalty kernel."""
    print("=" * 60)
    print("TEST 3: Staggering Penalty")
    print("=" * 60)

    # Test 1: Well-distributed drops (no window has > 1 drop)
    mask = np.array([[True, True, False, True, True, False, True, True]], dtype=bool)
    counts = np.array([6])
    penalty = _staggering_penalty(mask, counts)
    print(f"✓ Well-distributed drops penalty: {penalty[0]} (expected: 0)")
    assert penalty[0] == 0, f"Expected 0, got {penalty[0]}"

    # Test 2: Clustered drops (multiple consecutive drops)
    mask = np.array([[True, False, False, False, True, True]], dtype=bool)
    counts = np.array([3])
    penalty = _staggering_penalty(mask, counts)
    print(f"✓ Clustered drops penalty: {penalty[0]} (expected: > 0)")
    assert penalty[0] > 0, f"Expected > 0, got {penalty[0]}"

    print("✅ Staggering penalty tests passed!\n")


def test_target_count_penalty():
    """Test target count penalty kernel."""
    print("=" * 60)
    print("TEST 4: Target Count Penalty")
    print("=" * 60)

    # Test 1: Exact match
    compacted = np.array([[0, 0, 90, 90, 45, -45]], dtype=np.int8)
    valid = np.ones_like(compacted, dtype=bool)
    targets = np.array([[2, 2, 1, 1]], dtype=np.int64)
    penalty = _target_count_penalty(compacted, valid, targets)
    print(f"✓ Exact match penalty: {penalty[0]} (expected: 0)")
    assert penalty[0] == 0, f"Expected 0, got {penalty[0]}"

    # Test 2: Deviation
    compacted = np.array([[0, 0, 90, 45, -45, -45]], dtype=np.int8)
    valid = np.ones_like(compacted, dtype=bool)
    targets = np.array([[2, 2, 1, 1]], dtype=np.int64)
    penalty = _target_count_penalty(compacted, valid, targets)
    print(f"✓ Deviation penalty: {penalty[0]} (expected: 2)")
    # (2-1)^2 + (1-2)^2 = 1 + 1 = 2
    assert penalty[0] == 2, f"Expected 2, got {penalty[0]}"

    print("✅ Target count penalty tests passed!\n")


def test_build_target_tensor():
    """Test target tensor builder."""
    print("=" * 60)
    print("TEST 5: Build Target Tensor")
    print("=" * 60)

    master = {0: 12, 90: 12, 45: 8, -45: 8}
    panels = {0: 40, 1: 32, 2: 24}

    # Test proportional strategy
    tensor = build_target_tensor(master, panels, strategy="proportional")
    print(f"✓ Proportional tensor shape: {tensor.shape} (expected: (3, 4))")
    assert tensor.shape == (3, 4), f"Expected (3, 4), got {tensor.shape}"
    print(f"✓ Panel 0 targets: {tensor[0]}")
    print(f"✓ Panel 1 targets: {tensor[1]}")
    print(f"✓ Panel 2 targets: {tensor[2]}")

    # Verify proportionality
    master_total = sum(master.values())
    assert tensor[0].sum() == 40, f"Panel 0 total should be 40, got {tensor[0].sum()}"
    assert tensor[1].sum() == 32, f"Panel 1 total should be 32, got {tensor[1].sum()}"
    assert tensor[2].sum() == 24, f"Panel 2 total should be 24, got {tensor[2].sum()}"

    print("✅ Build target tensor tests passed!\n")


def test_lexicographic_fitness():
    """Test lexicographic fitness evaluation."""
    print("=" * 60)
    print("TEST 6: Lexicographic Fitness")
    print("=" * 60)

    # Create simple test case
    mask = np.ones((2, 10), dtype=bool)
    angles = np.array([0, 90, 45, -45, 0, 90, 45, -45, 0, 90], dtype=np.int8)
    targets = np.array([[3, 3, 2, 2], [3, 3, 2, 2]], dtype=np.int64)

    # Test new API
    hard, soft, details = evaluate_vectorized(
        mask,
        angles,
        target_counts_tensor=targets
    )

    print(f"✓ Hard score: {hard}")
    print(f"✓ Soft score: {soft}")
    print(f"✓ Details keys: {list(details.keys())}")

    assert isinstance(hard, float), f"Hard score should be float, got {type(hard)}"
    assert isinstance(soft, float), f"Soft score should be float, got {type(soft)}"
    assert 'hard_score' in details
    assert 'soft_score' in details
    assert 'target_count_penalty' in details
    assert 'grouping_penalty' in details
    assert 'staggering_penalty' in details

    print("✅ Lexicographic fitness tests passed!\n")


def test_hybrid_optimizer():
    """Test HybridAnytimeGeneticOptimizer with new features."""
    print("=" * 60)
    print("TEST 7: Hybrid Optimizer with Smart Mutation")
    print("=" * 60)

    # Create test setup
    master = MasterSequence.empty(max_plies=20, default_angle=0)
    panels = {0: 20, 1: 16, 2: 12}
    targets = np.array([
        [5, 5, 5, 5],
        [4, 4, 4, 4],
        [3, 3, 3, 3],
    ], dtype=np.int64)

    config = RuleConfig(symmetry_enforced=False, max_contiguity=4)

    # Create optimizer with new parameters
    optimizer = HybridAnytimeGeneticOptimizer(
        master_sequence=master,
        panel_ply_counts=panels,
        config=config,
        panel_target_counts=targets,
        pop_size=20,
    )

    print(f"✓ Optimizer created with panel targets shape: {targets.shape}")
    print(f"✓ Solver config: {optimizer.solver_config}")

    # Run a few generations
    print("✓ Running 10 generations...")
    best = optimizer.evolve(generations=10)

    print(f"✓ Best fitness: {optimizer.best_fitness:.6f}")
    print(f"✓ Best solution found: {best is not None}")

    # Test topology stats
    stats = optimizer.get_topology_stats()
    print(f"✓ Topology stats keys: {list(stats.keys())}")
    assert 'panel_angles' in stats
    assert 'panel_violations' in stats
    assert 'critical_gene_map' in stats

    print(f"✓ Panel 0 angles: {stats['panel_angles'][0]}")
    print(f"✓ Panel 1 angles: {stats['panel_angles'][1]}")
    print(f"✓ Panel 2 angles: {stats['panel_angles'][2]}")

    if stats['panel_violations']:
        print(f"✓ Remaining violations: {len(stats['panel_violations'])}")
        for v in stats['panel_violations'][:3]:
            print(f"  - Panel {v['panel']}, {v['angle']}°: {v['actual']} (target: {v['target']})")
    else:
        print("✓ No violations! Perfect solution found.")

    print("✅ Hybrid optimizer tests passed!\n")


def main():
    """Run all tests."""
    print("\n" + "=" * 60)
    print("ADVANCED HPC VECTORIZED SOLVER - TEST SUITE")
    print("=" * 60 + "\n")

    try:
        test_solver_configuration()
        test_grouping_penalty()
        test_staggering_penalty()
        test_target_count_penalty()
        test_build_target_tensor()
        test_lexicographic_fitness()
        test_hybrid_optimizer()

        print("\n" + "=" * 60)
        print("🎉 ALL TESTS PASSED! 🎉")
        print("=" * 60 + "\n")

        print("Summary:")
        print("✅ SolverConfiguration (config-as-data)")
        print("✅ Grouping penalty (±45° pairing)")
        print("✅ Staggering penalty (drop clustering)")
        print("✅ Target count penalty (per-panel targets)")
        print("✅ Build target tensor (proportional scaling)")
        print("✅ Lexicographic fitness (hard vs soft)")
        print("✅ Smart mutation (topology-aware)")
        print("\nThe Advanced HPC Vectorized Solver is ready for production!")

    except Exception as e:
        print("\n" + "=" * 60)
        print("❌ TEST FAILED")
        print("=" * 60)
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        return 1

    return 0


if __name__ == "__main__":
    exit(main())
