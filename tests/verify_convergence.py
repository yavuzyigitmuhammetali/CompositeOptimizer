#!/usr/bin/env python3
"""
CONVERGENCE VERIFICATION - Long-Duration Test (200 Generations)

Tests the HybridAnytimeGeneticOptimizer with the critical scenario:
- 3 panels with different ply counts
- Panel 2 needs 6x 0° (critical constraint)
- 200 generations to prove convergence

Goal: Verify that violations decrease to 0 or near-0 over time.
"""

import numpy as np
import time
from typing import Dict, Tuple
from core.matrix_model import MasterSequence, SolverConfiguration
from core.rules import RuleConfig
from solver.ga_engine import HybridAnytimeGeneticOptimizer


def setup_critical_scenario() -> Tuple[MasterSequence, Dict[int, int], np.ndarray, RuleConfig]:
    """
    Setup the critical test scenario with 0=IGNORE fix:
    - Panel 0: 40 plies
    - Panel 1: 38 plies (0° = IGNORED/FREE to allow optimizer flexibility)
    - Panel 2: 36 plies (CRITICAL: needs 6x 0°)

    The key test: Panel 1's 0° target is -1 (ignored), allowing the
    optimizer to freely adjust it to satisfy Panel 2's critical constraint.
    """
    # Master sequence (40 plies)
    master = MasterSequence.empty(max_plies=40, default_angle=0)

    # Panel ply counts
    panel_ply_counts = {0: 40, 1: 38, 2: 36}

    # Target counts per panel
    # CRITICAL FIX: Panel 1's 0° is -1 (IGNORED) to test the fix
    target_tensor = np.array([
        [12, 12, 8, 8],   # Panel 0: all angles constrained
        [-1, 11, 8, 7],   # Panel 1: 0° FREE (was 12, now -1 = IGNORE)
        [6, 11, 10, 9],   # Panel 2: CRITICAL - 6x 0°
    ], dtype=np.int64)

    # Rules (same as user's scenario)
    config = RuleConfig(
        symmetry_enforced=False,
        balance_enforced=True,
        ten_percent_rule=True,
        max_contiguity=4,
        disorientation_rule=True
    )

    return master, panel_ply_counts, target_tensor, config


def verify_convergence():
    """Main verification function - 200 generations."""
    print("\n" + "=" * 70)
    print("CONVERGENCE VERIFICATION - 200 Generations")
    print("=" * 70)
    print("Scenario: 3 Panels (40/38/36 plies)")
    print("  Panel 0: All angles constrained")
    print("  Panel 1: 0° IGNORED (FREE) - Tests 0=ignore fix")
    print("  Panel 2: CRITICAL - needs 6x 0°")
    print("=" * 70 + "\n")

    # Setup
    master, panel_ply_counts, target_tensor, config = setup_critical_scenario()

    # Create optimizer with clean weights (1.0 instead of 1e9)
    optimizer = HybridAnytimeGeneticOptimizer(
        master_sequence=master,
        panel_ply_counts=panel_ply_counts,
        config=config,
        panel_target_counts=target_tensor,
        pop_size=100,  # Larger population for better exploration
        mutation_rate=0.1,
    )

    print(f"Optimizer created:")
    print(f"  Population size: 100")
    print(f"  Solver config: {optimizer.solver_config}")
    print(f"  Panel targets:\n{target_tensor}")
    print("")

    # Run evolution with logging every 10 generations
    num_generations = 200
    log_interval = 10
    start_time = time.time()

    print("=" * 70)
    print(f"{'Gen':>5} | {'Hard Penalty':>15} | {'Soft Penalty':>15} | {'Violations':>12} | {'Time (s)':>10}")
    print("=" * 70)

    for gen in range(1, num_generations + 1):
        # Evolve one generation
        optimizer.evolve(generations=1)

        # Log every 10 generations
        if gen % log_interval == 0 or gen == 1:
            best_fit_tuple = optimizer.best_fitness  # (-hard, -soft)
            hard_penalty = -best_fit_tuple[0]
            soft_penalty = -best_fit_tuple[1]

            # Get violations count
            stats = optimizer.get_topology_stats()
            violations = len(stats.get('panel_violations', []))

            elapsed = time.time() - start_time
            print(f"{gen:5d} | {hard_penalty:15.2f} | {soft_penalty:15.2f} | {violations:12d} | {elapsed:10.2f}")

    print("=" * 70)

    # Final detailed report
    total_time = time.time() - start_time
    best_fit_tuple = optimizer.best_fitness
    hard_penalty = -best_fit_tuple[0]
    soft_penalty = -best_fit_tuple[1]

    print("\n" + "=" * 70)
    print("FINAL RESULTS")
    print("=" * 70)
    print(f"Best fitness tuple: {best_fit_tuple}")
    print(f"Hard penalty: {hard_penalty:.2f}")
    print(f"Soft penalty: {soft_penalty:.2f}")
    print(f"Total time: {total_time:.2f}s")
    print(f"Avg time per generation: {total_time / num_generations:.3f}s")

    # Detailed violation analysis
    stats = optimizer.get_topology_stats()
    violations = stats.get('panel_violations', [])

    print(f"\nViolations: {len(violations)}")
    if violations:
        print("Remaining violations:")
        for v in violations[:10]:  # Show first 10
            print(f"  - Panel {v['panel']}, {v['angle']}°: "
                  f"{v['actual']} (target: {v['target']}, deficit: {v['deficit']})")
        if len(violations) > 10:
            print(f"  ... and {len(violations) - 10} more")
    else:
        print("🎉 NO VIOLATIONS - Perfect solution achieved!")

    # Panel angle distribution
    print("\nFinal Panel Angle Distribution:")
    for panel_idx, angles in stats['panel_angles'].items():
        total = sum(angles.values())
        print(f"  Panel {panel_idx} ({total} plies): {angles}")

    # Convergence assessment
    print("\n" + "=" * 70)
    print("CONVERGENCE ASSESSMENT")
    print("=" * 70)

    if violations == 0:
        print("✅ EXCELLENT: Converged to perfect solution (0 violations)")
        print("   All hard constraints are satisfied.")
    elif len(violations) <= 3:
        print(f"✅ GOOD: Nearly converged ({len(violations)} violations)")
        print(f"   Hard penalty: {hard_penalty:.2f}")
        print("   Optimizer is making steady progress.")
    elif len(violations) <= 7:
        print(f"⚠️  MODERATE: Some violations remain ({len(violations)})")
        print(f"   Hard penalty: {hard_penalty:.2f}")
        print("   May need more generations or larger population.")
    else:
        print(f"🔴 POOR: Many violations remain ({len(violations)})")
        print(f"   Hard penalty: {hard_penalty:.2f}")
        print("   Possible issues: infeasible targets or insufficient exploration")

    # Performance check
    time_per_gen = total_time / num_generations
    if time_per_gen < 0.1:
        print(f"\n✅ PERFORMANCE: Excellent ({time_per_gen*1000:.1f}ms/gen)")
    elif time_per_gen < 0.5:
        print(f"\n✅ PERFORMANCE: Good ({time_per_gen*1000:.1f}ms/gen)")
    else:
        print(f"\n⚠️  PERFORMANCE: Slow ({time_per_gen:.2f}s/gen)")

    print("\n" + "=" * 70)


def main():
    """Run convergence verification."""
    try:
        verify_convergence()
        print("\n✅ Verification complete!\n")
        return 0
    except Exception as e:
        print("\n❌ Verification failed!")
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit(main())
