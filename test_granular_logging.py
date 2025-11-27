"""
Test granular penalty breakdown logging.

Verifies that the _format_penalty_breakdown method correctly extracts
and formats penalty details from genome fitness details.
"""

import numpy as np
from solver.ga_engine import DualChromosome
from ui.worker_anytime import AnytimeOptimizationWorker
from core.rules import RuleConfig


def test_penalty_breakdown_formatting():
    """Test that penalty breakdown is correctly formatted."""

    # Create a mock worker (minimal initialization)
    rule_config = RuleConfig()
    worker = AnytimeOptimizationWorker(
        target_counts={0: 10, 90: 10, 45: 5, -45: 5},
        rule_config=rule_config,
        num_panels=3,
        pop_size=10
    )

    # Create a mock genome with fitness details
    genome = DualChromosome(
        master_angles=np.array([0, 90, 45, -45] * 10, dtype=np.int8),
        priority_values=np.linspace(1.0, 0.0, 40)
    )

    # Add mock fitness details (simulating evaluate_vectorized output)
    genome._fitness_details = {
        'hard_score': 10.5,
        'soft_score': 36.0,
        'balance_penalty': np.array([2.0, 0.0, 0.0]),
        'symmetry_penalty': np.array([0.0, 0.0, 0.0]),
        'ten_percent_penalty': np.array([0.0, 0.0, 0.0]),
        'disorientation_violations': np.array([0.0, 0.0, 0.0]),
        'contiguity_overage': np.array([0.0, 0.0, 0.0]),
        'target_count_penalty': np.array([8.5, 0.0, 0.0]),
        'damtol_penalty': np.array([0.0, 0.0, 0.0]),
        'covering_penalty': np.array([0.0, 0.0, 0.0]),
        'delta_n_penalty': np.array([]),
        'grouping_penalty': np.array([12.5, 10.0, 8.0]),
        'staggering_penalty': np.array([24.0, 20.0, 18.0]),
        'panel_counts': np.array([40, 35, 30]),
    }

    # Test formatting
    breakdown = worker._format_penalty_breakdown(genome)

    print("=" * 60)
    print("GRANULAR PENALTY BREAKDOWN TEST")
    print("=" * 60)
    print(f"Breakdown: {breakdown}")
    print()

    # Verify expected components are present
    assert "Hard:" in breakdown, "Hard penalties should be present"
    assert "Soft:" in breakdown, "Soft penalties should be present"
    assert "Bal=2.0" in breakdown, "Balance penalty should be present"
    assert "Tgt=8.5" in breakdown, "Target count penalty should be present"
    assert "Grp=12.5" in breakdown, "Grouping penalty should be present"
    assert "Stg=24.0" in breakdown, "Staggering penalty should be present"

    # Verify zero penalties are excluded
    assert "Sym" not in breakdown, "Zero symmetry penalty should not be present"
    assert "Dis" not in breakdown, "Zero disorientation penalty should not be present"

    print("✓ All assertions passed!")
    print()

    # Test empty details
    genome_empty = DualChromosome(
        master_angles=np.array([0] * 10, dtype=np.int8),
        priority_values=np.ones(10)
    )
    breakdown_empty = worker._format_penalty_breakdown(genome_empty)
    assert breakdown_empty == "", "Empty details should return empty string"
    print("✓ Empty details test passed!")
    print()

    # Test all-zero penalties
    genome_zero = DualChromosome(
        master_angles=np.array([0] * 10, dtype=np.int8),
        priority_values=np.ones(10)
    )
    genome_zero._fitness_details = {
        'balance_penalty': np.array([0.0, 0.0]),
        'grouping_penalty': np.array([0.0, 0.0]),
        'staggering_penalty': np.array([0.0, 0.0]),
    }
    breakdown_zero = worker._format_penalty_breakdown(genome_zero)
    assert breakdown_zero == "", "All-zero penalties should return empty string"
    print("✓ All-zero penalties test passed!")
    print()

    print("=" * 60)
    print("Example log message with breakdown:")
    print("=" * 60)
    hard_penalty = 10.5
    soft_penalty = 36.0
    generation = 125
    log_msg = f"Gen {generation}: IMPROVEMENT! Hard={hard_penalty:.2f}, Soft={soft_penalty:.2f} {breakdown}"
    print(log_msg)
    print()


if __name__ == "__main__":
    test_penalty_breakdown_formatting()
    print("All tests passed! ✓")
