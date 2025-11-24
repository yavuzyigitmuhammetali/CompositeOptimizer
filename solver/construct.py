"""
Stack Builder - Phase 9.5 Bug Fix.
Now respects symmetry_enforced flag to support non-symmetric laminates.
"""
import numpy as np
import random
from numba import njit, int8
from core.dna import PLY_0, PLY_90, PLY_45, PLY_M45, LaminateDNA


class StackBuilder:
    """
    'The Architect': Generates initial populations.

    Phase 9.5 Critical Fix:
    - If symmetry_enforced=True: Generates symmetric laminates (Half + Mirror)
    - If symmetry_enforced=False: Generates full-count laminates (No mirroring)

    This fixes the bug where odd ply counts were silently rounded down.
    """

    @staticmethod
    def generate_smart_seed(target_counts: dict, symmetry_enforced: bool = True) -> np.ndarray:
        """
        Generates a valid laminate stack.

        Phase 9.5 Update: Respects symmetry_enforced flag!

        :param target_counts: Total required plies {0: 10, 90: 8, 45: 12, -45: 12}
        :param symmetry_enforced: If True, creates symmetric stack (half + mirror).
                                 If False, uses full counts directly (no mirroring).
        :return: A valid DNA array (symmetric or non-symmetric based on flag)

        Examples:
            >>> # Symmetric mode (default)
            >>> generate_smart_seed({0: 10, 90: 10, 45: 10, -45: 10}, True)
            # Returns 40 plies (symmetric)

            >>> # Non-symmetric mode (NEW!)
            >>> generate_smart_seed({0: 9, 90: 9, 45: 9, -45: 9}, False)
            # Returns 36 plies (non-symmetric, no data loss!)
        """
        # Extract counts
        n_0 = target_counts.get(0, 0)
        n_90 = target_counts.get(90, 0)
        n_p45 = target_counts.get(45, 0)
        n_m45 = target_counts.get(-45, 0)

        if symmetry_enforced:
            # SYMMETRIC MODE (Original behavior)
            # Work on half-stack and mirror
            half_0 = n_0 // 2
            half_90 = n_90 // 2
            half_p45 = n_p45 // 2
            half_m45 = n_m45 // 2

            # Create pool of blocks for half stack
            blocks = []
            blocks.extend([PLY_0] * half_0)
            blocks.extend([PLY_90] * half_90)
            blocks.extend([PLY_45] * half_p45)
            blocks.extend([PLY_M45] * half_m45)

            # Shuffle
            random.shuffle(blocks)

            # Convert to DNA
            half_stack_dna = np.array(blocks, dtype=np.int8)

            # Create full stack (mirroring)
            from core.dna import get_symmetry_mirror
            return get_symmetry_mirror(half_stack_dna)

        else:
            # NON-SYMMETRIC MODE (NEW - Phase 9.5)
            # Use FULL counts directly, no mirroring
            # This preserves odd ply counts without data loss!

            # Create pool with FULL counts
            blocks = []
            blocks.extend([PLY_0] * n_0)
            blocks.extend([PLY_90] * n_90)
            blocks.extend([PLY_45] * n_p45)
            blocks.extend([PLY_M45] * n_m45)

            # Shuffle for randomness
            random.shuffle(blocks)

            # Convert to DNA and return (NO MIRRORING)
            full_stack_dna = np.array(blocks, dtype=np.int8)
            return full_stack_dna

    @staticmethod
    def generate_constrained_seed(
        target_counts: dict,
        fixed_genes: np.ndarray,
        symmetry_enforced: bool = True
    ) -> np.ndarray:
        """
        Generate a laminate stack that respects user-defined locks (constraints).

        Phase 10: VMD Integration
        This is the CRITICAL function for VMD integration. It creates a GA seed that:
        1. Honors all locked plies from the Visual Matrix Designer
        2. Fills remaining FREE slots to meet target counts
        3. Maintains symmetry if required

        Args:
            target_counts: Total required plies {0: n, 90: n, 45: n, -45: n}
            fixed_genes: Lock vector from VMD (length = total_plies)
                        - Values 0-3: LOCKED to orientation (immutable)
                        - Value -1: FREE (GA can optimize)
            symmetry_enforced: If True, ensures symmetric distribution of FREE plies

        Returns:
            np.ndarray: Valid DNA array with locked cells preserved

        Raises:
            ValueError: If locked cells exceed target counts (over-constrained)

        Time Complexity: O(n) where n = len(fixed_genes)
        """
        total_plies = len(fixed_genes)

        # Step 1: Count how many of each orientation are ALREADY locked
        locked_counts = {PLY_0: 0, PLY_90: 0, PLY_45: 0, PLY_M45: 0}
        free_indices = []

        for idx, val in enumerate(fixed_genes):
            if val == -1:
                free_indices.append(idx)
            elif 0 <= val <= 3:
                locked_counts[val] += 1
            else:
                raise ValueError(f"Invalid fixed_genes value: {val} at index {idx}")

        # Step 2: Calculate how many MORE plies we need
        needed_counts = {
            PLY_0: target_counts.get(0, 0) - locked_counts[PLY_0],
            PLY_90: target_counts.get(90, 0) - locked_counts[PLY_90],
            PLY_45: target_counts.get(45, 0) - locked_counts[PLY_45],
            PLY_M45: target_counts.get(-45, 0) - locked_counts[PLY_M45]
        }

        # Step 3: Validate - check for over-constraint
        for ply_type, needed in needed_counts.items():
            if needed < 0:
                angle_map = {PLY_0: "0°", PLY_90: "90°", PLY_45: "+45°", PLY_M45: "-45°"}
                angle_name = angle_map[ply_type]
                locked = locked_counts[ply_type]
                target = target_counts.get({PLY_0: 0, PLY_90: 90, PLY_45: 45, PLY_M45: -45}[ply_type], 0)
                raise ValueError(
                    f"Over-constraint: {angle_name} has {locked} locked but target is {target}"
                )

        # Step 4: Check sufficient FREE slots
        total_needed = sum(needed_counts.values())
        if total_needed > len(free_indices):
            raise ValueError(
                f"Insufficient FREE slots: need {total_needed}, have {len(free_indices)}"
            )

        # Step 5: Create pool of plies to fill FREE slots
        fill_pool = []
        fill_pool.extend([PLY_0] * needed_counts[PLY_0])
        fill_pool.extend([PLY_90] * needed_counts[PLY_90])
        fill_pool.extend([PLY_45] * needed_counts[PLY_45])
        fill_pool.extend([PLY_M45] * needed_counts[PLY_M45])

        random.shuffle(fill_pool)

        # Step 6: Start with fixed_genes and fill FREE slots
        result = fixed_genes.copy()

        for i, free_idx in enumerate(free_indices[:len(fill_pool)]):
            result[free_idx] = fill_pool[i]

        # Step 7: Handle symmetry if required
        if symmetry_enforced:
            n = len(result)
            half = n // 2

            # Enforce symmetry by mirroring
            for i in range(half):
                mirror_idx = n - 1 - i
                if fixed_genes[i] != -1:
                    result[mirror_idx] = result[i]
                elif fixed_genes[mirror_idx] != -1:
                    result[i] = result[mirror_idx]
                else:
                    result[mirror_idx] = result[i]

        return result


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def generate_balanced_seed(target_counts: dict, symmetry_enforced: bool = True) -> np.ndarray:
    """
    Alias for generate_smart_seed with explicit balance-first strategy.
    Ensures ±45 plies are distributed to maintain balance.

    :param target_counts: Ply counts
    :param symmetry_enforced: Symmetry flag
    :return: DNA array
    """
    # For balanced stacks, we prioritize interleaving ±45 plies
    n_0 = target_counts.get(0, 0)
    n_90 = target_counts.get(90, 0)
    n_p45 = target_counts.get(45, 0)
    n_m45 = target_counts.get(-45, 0)

    if symmetry_enforced:
        # Half counts
        half_0 = n_0 // 2
        half_90 = n_90 // 2
        half_p45 = n_p45 // 2
        half_m45 = n_m45 // 2

        # Create interleaved ±45 pairs
        blocks = []
        blocks.extend([PLY_0] * half_0)
        blocks.extend([PLY_90] * half_90)

        # Add ±45 as pairs for better balance
        min_45 = min(half_p45, half_m45)
        for _ in range(min_45):
            blocks.extend([PLY_45, PLY_M45])

        # Add remaining +45 or -45
        blocks.extend([PLY_45] * (half_p45 - min_45))
        blocks.extend([PLY_M45] * (half_m45 - min_45))

        random.shuffle(blocks)
        half_stack_dna = np.array(blocks, dtype=np.int8)

        from core.dna import get_symmetry_mirror
        return get_symmetry_mirror(half_stack_dna)

    else:
        # Full counts, interleave ±45
        blocks = []
        blocks.extend([PLY_0] * n_0)
        blocks.extend([PLY_90] * n_90)

        # Interleave ±45
        min_45 = min(n_p45, n_m45)
        for _ in range(min_45):
            blocks.extend([PLY_45, PLY_M45])

        # Add remaining
        blocks.extend([PLY_45] * (n_p45 - min_45))
        blocks.extend([PLY_M45] * (n_m45 - min_45))

        random.shuffle(blocks)
        return np.array(blocks, dtype=np.int8)


