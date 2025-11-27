"""
Integration test for granular penalty logging.

Demonstrates the complete flow:
1. Optimizer runs and stores fitness details
2. Worker extracts and formats penalty breakdown
3. Log messages include granular breakdown
"""

import numpy as np
from core.matrix_model import MasterSequence, PriorityVector, SolverConfiguration
from core.rules import RuleConfig
from solver.ga_engine import HybridAnytimeGeneticOptimizer
from solver.topology import generate_topology
from solver.fitness_vectorized import evaluate_vectorized


def test_end_to_end_logging():
    """Test that fitness details flow correctly through the optimizer."""

    print("=" * 70)
    print("INTEGRATION TEST: Granular Penalty Logging")
    print("=" * 70)
    print()

    # Setup: Create a simple optimization problem
    print("Setting up optimization problem...")

    # Create a 40-ply master sequence
    master_seq = MasterSequence.empty(40, default_angle=0)

    # Panel ply counts (5 panels with progressive tapering)
    panel_ply_counts = {0: 40, 1: 35, 2: 30, 3: 25, 4: 20}

    # Target counts (intentionally unbalanced to trigger penalties)
    panel_target_counts = np.array([
        [10, 10, 10, 10],  # Panel 0: balanced
        [15, 10, 5, 5],    # Panel 1: unbalanced (triggers Balance penalty)
        [8, 8, 10, 4],     # Panel 2: unbalanced
        [6, 6, 7, 6],      # Panel 3: mostly balanced
        [5, 5, 5, 5],      # Panel 4: balanced
    ], dtype=np.int64)

    # Rules
    config = RuleConfig(
        max_contiguity=4,
        symmetry_enforced=False,
        disorientation_rule=True,
        damtol_rule=True,
    )

    solver_config = SolverConfiguration.from_rule_config(config)

    print(f"  Master plies: {master_seq.max_plies}")
    print(f"  Panels: {len(panel_ply_counts)}")
    print(f"  Rules: Contiguity={config.max_contiguity}, Disorientation={config.disorientation_rule}")
    print()

    # Create optimizer
    print("Creating optimizer...")
    optimizer = HybridAnytimeGeneticOptimizer(
        master_sequence=master_seq,
        panel_ply_counts=panel_ply_counts,
        config=config,
        panel_target_counts=panel_target_counts,
        solver_config=solver_config,
        pop_size=50,
        mutation_rate=0.1,
        priority_mutation_rate=0.05,
        freeze_priority_generations=10,
    )

    # Run optimization for a few generations
    print("Running optimization (20 generations)...")
    optimizer.evolve(generations=20)

    print()
    print("-" * 70)
    print("RESULTS")
    print("-" * 70)
    print()

    # Check that best genome has fitness details
    assert optimizer.best is not None, "Optimizer should have a best solution"
    assert hasattr(optimizer.best, '_fitness_details'), "Best genome should have _fitness_details"
    assert optimizer.best._fitness_details, "_fitness_details should not be empty"

    print("✓ Best genome has fitness details")
    print()

    # Display fitness details
    details = optimizer.best._fitness_details

    print("Fitness Details Structure:")
    print(f"  Keys: {list(details.keys())}")
    print()

    print("Hard Penalties:")
    hard_keys = ['balance_penalty', 'symmetry_penalty', 'ten_percent_penalty',
                 'disorientation_violations', 'contiguity_overage', 'target_count_penalty',
                 'damtol_penalty', 'covering_penalty', 'delta_n_penalty']

    for key in hard_keys:
        if key in details:
            val = details[key]
            if isinstance(val, np.ndarray):
                if len(val) > 0:
                    max_val = np.max(val)
                    print(f"  {key:30s}: max={max_val:.2f} (shape={val.shape})")
                else:
                    print(f"  {key:30s}: (empty array)")
            else:
                print(f"  {key:30s}: {val:.2f}")

    print()
    print("Soft Penalties:")
    soft_keys = ['grouping_penalty', 'staggering_penalty']

    for key in soft_keys:
        if key in details:
            val = details[key]
            if isinstance(val, np.ndarray):
                if len(val) > 0:
                    max_val = np.max(val)
                    print(f"  {key:30s}: max={max_val:.2f} (shape={val.shape})")
                else:
                    print(f"  {key:30s}: (empty array)")
            else:
                print(f"  {key:30s}: {val:.2f}")

    print()
    print("-" * 70)
    print("SIMULATED LOG MESSAGE")
    print("-" * 70)
    print()

    # Simulate the worker's formatting logic
    from ui.worker_anytime import AnytimeOptimizationWorker

    # Create minimal worker to use the formatting method
    worker = AnytimeOptimizationWorker(
        target_counts={0: 10, 90: 10, 45: 10, -45: 10},
        rule_config=config,
        num_panels=len(panel_ply_counts),
        pop_size=10
    )

    # Format the breakdown
    breakdown = worker._format_penalty_breakdown(optimizer.best)

    # Simulate the log message
    hard_penalty = -optimizer.best_fitness[0]
    soft_penalty = -optimizer.best_fitness[1]
    generation = 20

    log_msg = (
        f"Gen {generation}: IMPROVEMENT! "
        f"Hard={hard_penalty:.2f}, Soft={soft_penalty:.2f} {breakdown}"
    )

    print(f"Log Message:\n  {log_msg}")
    print()

    # Verify breakdown is not empty
    assert breakdown, "Breakdown should not be empty for this problem"
    print("✓ Breakdown successfully formatted")
    print()

    print("=" * 70)
    print("INTEGRATION TEST PASSED ✓")
    print("=" * 70)


if __name__ == "__main__":
    test_end_to_end_logging()
