"""
Debug script to demonstrate missing rule checks in vectorized fitness.

Creates a laminate that violates Balance/Symmetry/10% but passes
contiguity/disorientation, showing evaluate_vectorized returns ~1.0.
"""
import os
import sys
import numpy as np

# Ensure project root is on path
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from solver.fitness_vectorized import evaluate_vectorized


def main():
    # Single panel, four plies, all +45 (unbalanced, no -45 content).
    master_angles = np.array([45, 45, 45, 45], dtype=np.int8)

    # Mask keeps all plies; contiguity/disorientation penalties disabled via high limits.
    mask = np.ones((1, len(master_angles)), dtype=bool)

    fitness, details = evaluate_vectorized(
        mask,
        master_angles,
        max_contiguity=10,          # disable contiguity penalty
        disorientation_limit=90,    # disable disorientation penalty
        contiguity_weight=5.0,
        disorientation_weight=1.0,
        aggregation="worst",
    )

    print("Fitness:", fitness)
    print("Details:", details)

    # The laminate is clearly unbalanced (no -45) and would fail 10% rule,
    # yet fitness is ~1.0 because those checks are absent.
    if fitness >= 0.99:
        print("⚠ Suspiciously high fitness despite rule violations (missing Balance/Symmetry/10% checks).")
    else:
        print("Unexpected: fitness not high; adjust test scenario.")


if __name__ == "__main__":
    main()
