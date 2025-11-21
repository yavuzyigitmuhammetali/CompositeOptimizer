import numpy as np
import random
from numba import njit, int8
from core.dna import PLY_0, PLY_90, PLY_45, PLY_M45, LaminateDNA

class StackBuilder:
    """
    'The Architect': Generates initial populations that are
    guaranteed to be Symmetric and Balanced by construction (SB-Cycles).
    """

    @staticmethod
    def generate_smart_seed(target_counts: dict) -> np.ndarray:
        """
        Generates a valid half-stack using SB-Cycles.
        :param target_counts: Total required plies {0: 10, 90: 8, 45: 12, -45: 12}
        :return: A full symmetric, balanced array.
        """
        # 1. Extract counts
        n_0 = target_counts.get(0, 0)
        n_90 = target_counts.get(90, 0)
        n_p45 = target_counts.get(45, 0)
        n_m45 = target_counts.get(-45, 0)

        # 2. Validate assumptions for SB-Cycle
        # For this generator, we assume Symmetry/Balance are enforced inputs.
        # So we work on Half-Stack.
        half_0 = n_0 // 2
        half_90 = n_90 // 2
        # For balanced ±45, we add them as pairs to the half-stack.
        # If total +45 is 10, half-stack needs 5.
        # But to ensure balance in the half-stack itself (heuristic preference),
        # we treat them as pairs if possible.
        # Simplified Strategy: Just dump needed half-counts into a list and shuffle.
        half_p45 = n_p45 // 2
        half_m45 = n_m45 // 2

        # 3. Create the pool of blocks for the HALF stack
        blocks = []

        # Add 0s
        blocks.extend([PLY_0] * half_0)
        # Add 90s
        blocks.extend([PLY_90] * half_90)

        # Add 45s and -45s.
        # To help with Contiguity, we add them as individual plies to the pool
        # and let shuffle distribute them.
        blocks.extend([PLY_45] * half_p45)
        blocks.extend([PLY_M45] * half_m45)

        # 4. Shuffle (Randomize placement)
        random.shuffle(blocks)

        # 5. Convert to DNA
        half_stack_dna = np.array(blocks, dtype=np.int8)

        # 6. Create Full Stack (Mirroring)
        # Use the optimized DNA kernel
        from core.dna import get_symmetry_mirror
        return get_symmetry_mirror(half_stack_dna)
