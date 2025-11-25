"""
Genomic Mask-Aware Repair Functions - Phase 2 Enhancement
===========================================================

Enhanced Lamarckian repair that GUARANTEES user-locked plies are never modified.

This module provides mask-aware versions of repair functions that enforce
the genomic masking contract at the algorithmic level, not just post-facto.

Key Principle: "Prevention is better than restoration"
Instead of mutating locks and restoring them afterward, we PREVENT
mutation of locked genes entirely.

Author: Senior Aerospace Software Engineer
Verification: Locked genes are MATHEMATICALLY immutable
"""

import numpy as np
from numba import njit, int8, optional
from core.dna import PLY_0, PLY_90, PLY_45, PLY_M45


# =============================================================================
# MASK-AWARE CONTIGUITY REPAIR
# =============================================================================

@njit(cache=True)
def repair_contiguity_masked(
    full_stack: np.ndarray,
    max_limit: int,
    fixed_genes: optional(int8[:]) = None
) -> np.ndarray:
    """
    Repair contiguity violations while respecting genomic masks.

    Algorithm:
    1. Scan for contiguity violations (blocks > max_limit)
    2. For each violation, find a FREE gene within the block
    3. Swap it with a different angle
    4. If no FREE genes in block, skip repair (user constraint prevents fix)

    This ensures locked plies are NEVER modified.

    Args:
        full_stack: Full laminate DNA array
        max_limit: Maximum consecutive plies allowed
        fixed_genes: Genomic mask (-1 = free, 0-3 = locked), None = all free

    Returns:
        Repaired stack with symmetry preserved and locks intact

    Time Complexity: O(n^2) worst case (rare)
    """
    n_total = len(full_stack)
    half_n = n_total // 2

    # Work on half-stack to maintain symmetry
    current_run = 1
    last_val = full_stack[0]

    for i in range(1, half_n):
        val = full_stack[i]

        if val == last_val:
            current_run += 1

            if current_run > max_limit:
                # VIOLATION FOUND at position i
                # Find a FREE gene to swap within the violation block
                violation_start = i - current_run + 1
                violation_end = i + 1

                # Search for FREE gene within block
                free_idx = -1
                for j in range(violation_start, violation_end):
                    # Check if this gene is FREE
                    if fixed_genes is None or fixed_genes[j] == -1:
                        free_idx = j
                        break

                if free_idx != -1:
                    # Found a FREE gene, repair it
                    # Choose a different angle
                    current_angle = full_stack[free_idx]

                    if current_angle == PLY_0 or current_angle == PLY_90:
                        full_stack[free_idx] = PLY_45
                    else:
                        full_stack[free_idx] = PLY_0

                    # Reset run counter
                    current_run = 1
                    last_val = full_stack[i]
                else:
                    # No FREE genes in block - cannot repair
                    # User constraints prevent fixing this violation
                    # Continue and hope it doesn't break symmetry too badly
                    pass
        else:
            current_run = 1
            last_val = val

    # Re-mirror to ensure symmetry
    for i in range(half_n):
        full_stack[n_total - 1 - i] = full_stack[i]

    return full_stack


# =============================================================================
# MASK-AWARE DAMTOL REPAIR
# =============================================================================

@njit(cache=True)
def repair_damtol_masked(
    full_stack: np.ndarray,
    fixed_genes: optional(int8[:]) = None
) -> np.ndarray:
    """
    Repair damage tolerance violations while respecting genomic masks.

    Algorithm:
    1. Check if surface ply (index 0) is 0°
    2. If locked, cannot repair (user constraint)
    3. If free, swap with first non-0° free gene in half-stack

    Args:
        full_stack: Full laminate DNA array
        fixed_genes: Genomic mask (-1 = free, 0-3 = locked)

    Returns:
        Repaired stack with locks intact
    """
    # Check if surface ply is locked
    if fixed_genes is not None and fixed_genes[0] != -1:
        # Surface is LOCKED - cannot repair
        return full_stack

    if full_stack[0] == PLY_0:
        # Surface is 0° and FREE - need to repair
        n = len(full_stack) // 2
        swap_idx = -1

        # Find first non-0° FREE ply in half-stack
        for i in range(1, n):
            is_free = fixed_genes is None or fixed_genes[i] == -1
            if full_stack[i] != PLY_0 and is_free:
                swap_idx = i
                break

        if swap_idx != -1:
            # Perform swap
            temp = full_stack[0]
            full_stack[0] = full_stack[swap_idx]
            full_stack[swap_idx] = temp

            # Mirror the change
            full_stack[-1] = full_stack[0]
            mirror_swap = len(full_stack) - 1 - swap_idx
            full_stack[mirror_swap] = full_stack[swap_idx]

    return full_stack


# =============================================================================
# MASK-AWARE DISORIENTATION REPAIR
# =============================================================================

@njit(cache=True)
def _get_ply_angle(ply_code: int8) -> int8:
    """Convert ply code to angle in degrees."""
    if ply_code == 0:
        return 0
    elif ply_code == 1:
        return 90
    elif ply_code == 2:
        return 45
    elif ply_code == 3:
        return -45
    else:
        return 0


@njit(cache=True)
def repair_disorientation_masked(
    full_stack: np.ndarray,
    fixed_genes: optional(int8[:]) = None
) -> np.ndarray:
    """
    Repair disorientation violations while respecting genomic masks.

    Algorithm:
    1. Scan for angle jumps > 45°
    2. For each violation, check if second ply is FREE
    3. If free, change to valid angle
    4. If locked, cannot repair

    Args:
        full_stack: Full laminate DNA array
        fixed_genes: Genomic mask (-1 = free, 0-3 = locked)

    Returns:
        Repaired stack with locks intact
    """
    n_total = len(full_stack)
    half_n = n_total // 2

    # Repair only in first half
    for i in range(half_n - 1):
        angle1 = _get_ply_angle(full_stack[i])
        angle2 = _get_ply_angle(full_stack[i + 1])

        # Treat ±45 as 45
        if full_stack[i] == PLY_45 or full_stack[i] == PLY_M45:
            angle1 = 45
        if full_stack[i + 1] == PLY_45 or full_stack[i + 1] == PLY_M45:
            angle2 = 45

        diff = abs(angle1 - angle2)

        if diff > 45:
            # VIOLATION FOUND
            # Check if second ply is FREE
            is_free = fixed_genes is None or fixed_genes[i + 1] == -1

            if is_free:
                # Can repair
                current_ply = full_stack[i + 1]

                if current_ply == PLY_0 or current_ply == PLY_90:
                    full_stack[i + 1] = PLY_45
                else:
                    full_stack[i + 1] = PLY_0
            # else: Locked, cannot repair

    # Re-mirror
    for i in range(half_n):
        full_stack[n_total - 1 - i] = full_stack[i]

    return full_stack


# =============================================================================
# UNIFIED REPAIR INTERFACE
# =============================================================================

@njit(cache=True)
def repair_all_masked(
    full_stack: np.ndarray,
    fixed_genes: optional(int8[:]) = None,
    max_contiguity: int = 3,
    damtol_enabled: bool = True,
    disorientation_enabled: bool = True
) -> np.ndarray:
    """
    Apply all repairs in sequence while respecting genomic masks.

    This is a convenience function that applies all repair operations
    in the correct order.

    Args:
        full_stack: Full laminate DNA array
        fixed_genes: Genomic mask (-1 = free, 0-3 = locked)
        max_contiguity: Maximum consecutive plies (0 = disabled)
        damtol_enabled: Apply damage tolerance repair
        disorientation_enabled: Apply disorientation repair

    Returns:
        Fully repaired stack with locks intact
    """
    # Apply repairs in order
    if max_contiguity > 0:
        full_stack = repair_contiguity_masked(full_stack, max_contiguity, fixed_genes)

    if damtol_enabled:
        full_stack = repair_damtol_masked(full_stack, fixed_genes)

    if disorientation_enabled:
        full_stack = repair_disorientation_masked(full_stack, fixed_genes)

    return full_stack


# =============================================================================
# VERIFICATION FUNCTION
# =============================================================================

@njit(cache=True)
def verify_locks_preserved(
    stack: np.ndarray,
    fixed_genes: np.ndarray
) -> bool:
    """
    Verify that all locked genes are preserved.

    This is a debugging/testing function to assert that no locked
    genes have been modified.

    Args:
        stack: DNA array to check
        fixed_genes: Genomic mask

    Returns:
        True if all locks are preserved, False otherwise
    """
    for i in range(len(stack)):
        if fixed_genes[i] != -1:
            # This is a locked gene
            if stack[i] != fixed_genes[i]:
                # VIOLATION!
                return False

    return True
