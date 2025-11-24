"""
Test Script: Constraint-Aware GA Integration (Phase 10)

This script verifies that the Visual Matrix Designer constraints are properly
integrated into the Genetic Algorithm optimization pipeline.

Test Scenarios:
1. Lock extraction from blueprint
2. Constrained seed generation
3. Constrained crossover (locks preserved)
4. Constrained mutation (locks never mutated)
5. End-to-end optimization with locks

Author: Boeing Composite Optimizer Team
"""

import numpy as np
from core.matrix_model import MatrixBlueprint, FREE, FORCED_EMPTY, LOCKED_0, LOCKED_90, LOCKED_45, LOCKED_M45
from core.constraints import get_row_lock_vector, get_effective_target_counts, get_mutable_indices
from solver.construct import StackBuilder
from solver.ga_engine import GeneticOptimizer
from core.rules import RuleConfig
from core.dna import PLY_0, PLY_90, PLY_45, PLY_M45


def test_1_lock_extraction():
    """Test 1: Extract lock constraints from blueprint."""
    print("=" * 70)
    print("TEST 1: Lock Extraction from Blueprint")
    print("=" * 70)

    # Create a blueprint with mixed locks
    blueprint = MatrixBlueprint(max_plies=10, num_panels=3)

    # Lock some rows
    blueprint.grid[0, :] = LOCKED_0      # Row 0: All panels locked to 0°
    blueprint.grid[1, :] = LOCKED_90     # Row 1: All panels locked to 90°
    blueprint.grid[2, 0] = LOCKED_45     # Row 2: Only P1 locked to +45°
    blueprint.grid[5, :] = FORCED_EMPTY  # Row 5: All panels dropped

    print(f"Blueprint: {blueprint.max_plies} rows x {blueprint.num_panels} panels")
    print("\nExpected Locks:")
    print("  Row 0: LOCKED_0 (all panels agree)")
    print("  Row 1: LOCKED_90 (all panels agree)")
    print("  Row 2: LOCKED_45 (Panel 0 locked, others FREE)")
    print("  Row 5: FREE (FORCED_EMPTY is not a lock)")
    print("  Other rows: FREE")

    # Extract locks
    try:
        fixed_genes = get_row_lock_vector(blueprint)
        print("\n✓ Lock extraction successful!")
        print(f"\nExtracted fixed_genes: {fixed_genes}")
        print(f"\nLock Analysis:")
        print(f"  - Row 0: {fixed_genes[0]} (expected: {LOCKED_0})")
        print(f"  - Row 1: {fixed_genes[1]} (expected: {LOCKED_90})")
        print(f"  - Row 2: {fixed_genes[2]} (expected: {LOCKED_45})")
        print(f"  - Row 5: {fixed_genes[5]} (expected: -1 FREE)")

        # Verify
        assert fixed_genes[0] == LOCKED_0, "Row 0 should be locked to 0°"
        assert fixed_genes[1] == LOCKED_90, "Row 1 should be locked to 90°"
        assert fixed_genes[2] == LOCKED_45, "Row 2 should be locked to +45°"
        assert fixed_genes[5] == -1, "Row 5 should be FREE (FORCED_EMPTY is not a lock)"

        print("\n✅ TEST 1 PASSED: Lock extraction working correctly!")
        return True

    except Exception as e:
        print(f"\n❌ TEST 1 FAILED: {e}")
        return False


def test_2_conflict_detection():
    """Test 2: Detect conflicting locks."""
    print("\n" + "=" * 70)
    print("TEST 2: Conflict Detection")
    print("=" * 70)

    # Create a blueprint with conflicting locks
    blueprint = MatrixBlueprint(max_plies=10, num_panels=3)

    # Create conflict: Row 0 locked to different orientations in different panels
    blueprint.grid[0, 0] = LOCKED_0   # Panel 0: Row 0 = 0°
    blueprint.grid[0, 1] = LOCKED_90  # Panel 1: Row 0 = 90° ❌ CONFLICT!

    print("Created conflict:")
    print("  Panel 0, Row 0: LOCKED_0")
    print("  Panel 1, Row 0: LOCKED_90")
    print("\nExpected: ValueError should be raised")

    try:
        fixed_genes = get_row_lock_vector(blueprint)
        print(f"\n❌ TEST 2 FAILED: No error raised! Got fixed_genes: {fixed_genes}")
        return False

    except ValueError as e:
        print(f"\n✓ Conflict detected correctly!")
        print(f"Error message:\n{e}")
        print("\n✅ TEST 2 PASSED: Conflict detection working!")
        return True


def test_3_constrained_seed_generation():
    """Test 3: Generate seeds that respect locks."""
    print("\n" + "=" * 70)
    print("TEST 3: Constrained Seed Generation")
    print("=" * 70)

    # Define locks: First 5 plies locked, rest FREE
    fixed_genes = np.array([0, 0, 1, 1, 2, -1, -1, -1, -1, -1], dtype=np.int8)
    target_counts = {0: 3, 90: 3, 45: 2, -45: 2}  # Total: 10 plies
    # Locked: 2x 0°, 2x 90°, 1x +45°
    # Need: 1 more 0°, 1 more 90°, 1 more +45°, 2x -45°

    print(f"Fixed genes: {fixed_genes}")
    print(f"Target counts: {target_counts}")
    print(f"Expected: Rows 0-4 locked, rows 5-9 filled to meet targets")

    try:
        stack = StackBuilder.generate_constrained_seed(
            target_counts,
            fixed_genes,
            symmetry_enforced=False
        )

        print(f"\n✓ Seed generated: {stack}")

        # Verify locks are preserved
        for i in range(5):
            if stack[i] != fixed_genes[i]:
                print(f"❌ TEST 3 FAILED: Lock at position {i} was mutated!")
                print(f"   Expected: {fixed_genes[i]}, Got: {stack[i]}")
                return False

        # Verify target counts
        actual_counts = {
            0: np.sum(stack == PLY_0),
            90: np.sum(stack == PLY_90),
            45: np.sum(stack == PLY_45),
            -45: np.sum(stack == PLY_M45)
        }

        print(f"\nActual counts: {actual_counts}")
        print(f"Target counts: {target_counts}")

        for angle, target in target_counts.items():
            if actual_counts[angle] != target:
                print(f"❌ TEST 3 FAILED: Count mismatch for {angle}°")
                return False

        print("\n✅ TEST 3 PASSED: Constrained seed generation working!")
        return True

    except Exception as e:
        print(f"\n❌ TEST 3 FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_4_constrained_evolution():
    """Test 4: Verify GA respects locks during evolution."""
    print("\n" + "=" * 70)
    print("TEST 4: Constrained Evolution (5 generations)")
    print("=" * 70)

    # Define locks
    fixed_genes = np.array([0, 0, 1, 1, -1, -1, -1, -1], dtype=np.int8)
    target_counts = {0: 2, 90: 2, 45: 2, -45: 2}

    print(f"Fixed genes: {fixed_genes}")
    print(f"Target counts: {target_counts}")
    print(f"Running GA for 5 generations with constrained mode...\n")

    config = RuleConfig(
        symmetry_enforced=False,
        balance_enforced=False,
        ten_percent_rule=False,
        damtol_rule=False,
        max_contiguity=4,
        disorientation_rule=False
    )

    try:
        ga = GeneticOptimizer(
            target_counts=target_counts,
            config=config,
            pop_size=20,
            mutation_rate=0.2,
            fixed_genes=fixed_genes
        )

        ga.initialize_population()
        print(f"✓ Population initialized ({len(ga.population)} individuals)")

        # Verify all initial individuals respect locks
        for i, ind in enumerate(ga.population):
            for lock_idx in range(4):  # First 4 are locked
                if ind[lock_idx] != fixed_genes[lock_idx]:
                    print(f"❌ TEST 4 FAILED: Individual {i} violates lock at position {lock_idx}")
                    return False

        print("✓ All initial individuals respect locks")

        # Run 5 generations
        for gen in range(5):
            fitness_scores = [ga.calculate_fitness(ind) for ind in ga.population]
            best_fitness = max(fitness_scores)
            print(f"Gen {gen}: Best Fitness = {best_fitness:.6f}")

            # Evolve
            sorted_pop = [x for _, x in sorted(
                zip(fitness_scores, ga.population),
                key=lambda pair: pair[0],
                reverse=True
            )]

            new_pop = sorted_pop[:2]  # Elitism

            while len(new_pop) < ga.pop_size:
                parent1 = ga._tournament_select(fitness_scores)
                parent2 = ga._tournament_select(fitness_scores)

                child = ga._crossover_gene_rank(parent1, parent2)
                child = ga._mutate(child)

                # VMD: Restore locks
                if ga.has_constraints:
                    child = ga._restore_locks(child)

                new_pop.append(child)

            ga.population = new_pop

            # Verify all individuals still respect locks
            for i, ind in enumerate(ga.population):
                for lock_idx in range(4):
                    if ind[lock_idx] != fixed_genes[lock_idx]:
                        print(f"❌ TEST 4 FAILED: Gen {gen}, Individual {i} violates lock at position {lock_idx}")
                        print(f"   Expected: {fixed_genes[lock_idx]}, Got: {ind[lock_idx]}")
                        return False

        print("\n✓ All individuals maintained locks through 5 generations!")
        print("✅ TEST 4 PASSED: Constrained evolution working!")
        return True

    except Exception as e:
        print(f"\n❌ TEST 4 FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_5_end_to_end():
    """Test 5: Full integration with blueprint and GA."""
    print("\n" + "=" * 70)
    print("TEST 5: End-to-End Blueprint → GA Integration")
    print("=" * 70)

    # Create a realistic blueprint
    blueprint = MatrixBlueprint(max_plies=20, num_panels=3)

    # Lock outer plies (typical aerospace requirement)
    blueprint.grid[0, :] = LOCKED_45    # Outer ply: +45°
    blueprint.grid[1, :] = LOCKED_M45   # -45°
    blueprint.grid[18, :] = LOCKED_M45  # Mirror
    blueprint.grid[19, :] = LOCKED_45   # Outer ply

    # Set ply counts for panels (use ply count feature)
    blueprint.grid[15:, 1] = FORCED_EMPTY  # Panel 1: Only 15 plies
    blueprint.grid[10:, 2] = FORCED_EMPTY  # Panel 2: Only 10 plies

    print("Blueprint Configuration:")
    print("  - Master: 20 plies")
    print("  - Panel 0: 20 plies (full)")
    print("  - Panel 1: 15 plies (dropped from row 15)")
    print("  - Panel 2: 10 plies (dropped from row 10)")
    print("  - Outer plies locked: +45°/-45° sandwich")

    # Extract constraints
    try:
        fixed_genes = get_row_lock_vector(blueprint)
        effective_targets = get_effective_target_counts(blueprint)

        print(f"\n✓ Lock Constraints Extracted")
        print(f"  Locked plies: {np.sum(fixed_genes != -1)}")
        print(f"  FREE plies: {np.sum(fixed_genes == -1)}")
        print(f"\n✓ Effective Target Counts: {effective_targets}")

        # Run GA
        config = RuleConfig(
            symmetry_enforced=True,
            balance_enforced=True,
            ten_percent_rule=False,
            damtol_rule=False,
            max_contiguity=4,
            disorientation_rule=False
        )

        # Adjust targets to ensure balance (required by balance_enforced)
        target_counts = {0: 5, 90: 5, 45: 5, -45: 5}

        ga = GeneticOptimizer(
            target_counts=target_counts,
            config=config,
            pop_size=50,
            mutation_rate=0.1,
            fixed_genes=fixed_genes
        )

        ga.initialize_population()
        print(f"\n✓ GA initialized with {len(ga.population)} individuals")

        # Run 10 generations
        print("\nRunning optimization (10 generations)...")
        for gen in range(10):
            fitness_scores = [ga.calculate_fitness(ind) for ind in ga.population]
            best_fitness = max(fitness_scores)

            if gen % 5 == 0:
                print(f"  Gen {gen}: Best Fitness = {best_fitness:.6f}")

            # Evolve
            sorted_pop = [x for _, x in sorted(
                zip(fitness_scores, ga.population),
                key=lambda pair: pair[0],
                reverse=True
            )]

            new_pop = sorted_pop[:2]

            while len(new_pop) < ga.pop_size:
                parent1 = ga._tournament_select(fitness_scores)
                parent2 = ga._tournament_select(fitness_scores)
                child = ga._crossover_gene_rank(parent1, parent2)
                child = ga._mutate(child)
                if ga.has_constraints:
                    child = ga._restore_locks(child)
                new_pop.append(child)

            ga.population = new_pop

        # Get best solution
        final_fitness = [ga.calculate_fitness(ind) for ind in ga.population]
        best_stack = max(zip(final_fitness, ga.population), key=lambda x: x[0])[1]

        print(f"\n✓ Optimization complete!")
        print(f"  Final best fitness: {max(final_fitness):.6f}")
        print(f"  Best stack: {best_stack}")

        # Verify locks were maintained
        print(f"\nVerifying lock integrity...")
        lock_violations = 0
        for idx, lock_val in enumerate(fixed_genes):
            if lock_val != -1:
                if best_stack[idx] != lock_val:
                    print(f"  ❌ Lock violation at row {idx}: expected {lock_val}, got {best_stack[idx]}")
                    lock_violations += 1

        if lock_violations > 0:
            print(f"\n❌ TEST 5 FAILED: {lock_violations} lock violations detected!")
            return False

        print("  ✓ All locks maintained!")
        print("\n✅ TEST 5 PASSED: End-to-end integration working!")
        return True

    except Exception as e:
        print(f"\n❌ TEST 5 FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Run all tests."""
    print("\n" + "=" * 70)
    print("CONSTRAINT-AWARE GA INTEGRATION TEST SUITE")
    print("Phase 10: Visual Matrix Designer Constraint Integration")
    print("=" * 70)

    results = {
        "Lock Extraction": test_1_lock_extraction(),
        "Conflict Detection": test_2_conflict_detection(),
        "Constrained Seed Generation": test_3_constrained_seed_generation(),
        "Constrained Evolution": test_4_constrained_evolution(),
        "End-to-End Integration": test_5_end_to_end()
    }

    print("\n" + "=" * 70)
    print("TEST SUMMARY")
    print("=" * 70)

    passed = sum(results.values())
    total = len(results)

    for test_name, result in results.items():
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status}  {test_name}")

    print("=" * 70)
    print(f"TOTAL: {passed}/{total} tests passed")

    if passed == total:
        print("\n🎉 ALL TESTS PASSED! Constraint integration is working correctly!")
        return 0
    else:
        print(f"\n⚠️  {total - passed} test(s) failed. Please review the output above.")
        return 1


if __name__ == "__main__":
    import sys
    sys.exit(main())
