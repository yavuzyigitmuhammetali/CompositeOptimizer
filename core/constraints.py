"""
Constraint Extraction Module for Visual Matrix Designer.

This module provides the critical bridge between the VMD's multi-panel lock blueprint
and the Genetic Algorithm's single-column master laminate optimization.

Key Function: get_row_lock_vector()
- Aggregates locks from all panels into a single master constraint vector
- Detects physical impossibilities (conflicting locks)
- Output format matches GA's DNA encoding (0-3 for locked, -1 for free)

Author: Boeing Composite Optimizer Team
"""

from __future__ import annotations

import numpy as np
from typing import Tuple, Optional, Dict
from numba import njit

from core.matrix_model import MatrixBlueprint, CellState, is_locked_state


# ============================================================================
# NUMBA-ACCELERATED CONSTRAINT AGGREGATION
# ============================================================================

@njit(cache=True)
def aggregate_row_locks(grid: np.ndarray, row_idx: int) -> Tuple[int, int, int]:
    """
    Aggregate locks for a single row across all panels.

    Rule: If ANY panel has this row locked, the master row MUST be locked to that orientation.
    Conflict: If different panels lock the same row to DIFFERENT orientations, it's physically impossible.

    Args:
        grid: 2D NumPy array of shape (max_plies, num_panels), dtype=int8
        row_idx: Row index to check (0-indexed)

    Returns:
        Tuple[int, int, int]: (lock_value, conflict_panel_a, conflict_panel_b)
            - If FREE: (-1, -1, -1) - no locks found, master row is free for GA
            - If LOCKED: (orientation_code, -1, -1) - all locks agree, use this orientation
            - If CONFLICT: (first_lock_value, panel_a, panel_b) - conflicting locks detected

    Time Complexity: O(num_panels) - single pass through row

    Examples:
        >>> grid = np.array([[0, 0, 0], [1, 1, 2], [-1, -1, -1]], dtype=np.int8)
        >>> aggregate_row_locks(grid, 0)  # Row 0: All panels locked to 0°
        (0, -1, -1)

        >>> aggregate_row_locks(grid, 1)  # Row 1: P1=90°, P2=90°, P3=+45° - CONFLICT!
        (1, 1, 2)

        >>> aggregate_row_locks(grid, 2)  # Row 2: All FREE
        (-1, -1, -1)
    """
    rows, cols = grid.shape

    if row_idx < 0 or row_idx >= rows:
        return -1, -1, -1

    first_lock_value = -1
    first_lock_panel = -1

    for panel_idx in range(cols):
        cell_value = grid[row_idx, panel_idx]

        # Skip non-locked states (FREE=-1, FORCED_EMPTY=-2)
        if cell_value < 0:
            continue

        # This is a locked cell (0-3)
        if first_lock_value == -1:
            # First lock encountered
            first_lock_value = cell_value
            first_lock_panel = panel_idx
        else:
            # Subsequent lock - check for conflict
            if cell_value != first_lock_value:
                # CONFLICT DETECTED!
                # Example: Panel 0 says Row 5 is 0°, but Panel 3 says Row 5 is 90°
                # This is physically impossible (same ply can't have two orientations)
                return first_lock_value, first_lock_panel, panel_idx

    return first_lock_value, -1, -1


@njit(cache=True)
def extract_fixed_genes(grid: np.ndarray) -> Tuple[np.ndarray, bool, int, int, int, int]:
    """
    Extract master lock vector from blueprint grid.

    This is "The Aggregator" - scans all panels and creates a single constraint vector
    that the GA will treat as immutable.

    Args:
        grid: Blueprint grid of shape (max_plies, num_panels)

    Returns:
        Tuple containing:
            - fixed_genes: 1D array of length max_plies, values are:
                * 0-3: Row is LOCKED to this orientation (GA cannot modify)
                * -1: Row is FREE (GA can optimize)
            - has_conflict: True if conflicting locks detected
            - conflict_row: Row index where conflict occurred (-1 if none)
            - conflict_panel_a: First panel in conflict (-1 if none)
            - conflict_panel_b: Second panel in conflict (-1 if none)
            - conflict_val_a: First lock value in conflict (-1 if none)

    Time Complexity: O(max_plies * num_panels) - must scan entire grid

    Example:
        Blueprint Grid (3 rows x 3 panels):
        Row 0: [0°,  0°,  0°]   → Master Row 0 = LOCKED_0
        Row 1: [90°, -1,  -1]   → Master Row 1 = LOCKED_90 (one lock is enough)
        Row 2: [-1,  -1,  -1]   → Master Row 2 = FREE (GA decides)

        Output: fixed_genes = [0, 1, -1]
    """
    rows, cols = grid.shape
    fixed_genes = np.full(rows, -1, dtype=np.int8)  # Start with all FREE

    for row_idx in range(rows):
        lock_val, panel_a, panel_b = aggregate_row_locks(grid, row_idx)

        # Check for conflict
        if panel_a != -1:  # Conflict detected
            # Return partial result + conflict info
            conflict_val_b = grid[row_idx, panel_b]
            return fixed_genes, True, row_idx, panel_a, panel_b, lock_val

        # No conflict - apply lock (or keep as FREE if lock_val == -1)
        fixed_genes[row_idx] = lock_val

    return fixed_genes, False, -1, -1, -1, -1


# ============================================================================
# PUBLIC API
# ============================================================================

def get_row_lock_vector(blueprint: MatrixBlueprint) -> np.ndarray:
    """
    Extract the master lock constraint vector from a MatrixBlueprint.

    This is the PRIMARY INTERFACE for GA integration. Call this function to convert
    the VMD's 2D lock grid into a 1D constraint vector that the GeneticOptimizer can use.

    Args:
        blueprint: MatrixBlueprint instance with user-defined locks

    Returns:
        np.ndarray: 1D array of length max_plies, dtype=int8
            - Values 0-3: LOCKED to orientation (0°, 90°, +45°, -45°)
            - Value -1: FREE (GA can optimize)

    Raises:
        ValueError: If conflicting locks are detected (physical impossibility)

    Time Complexity: O(max_plies * num_panels)

    Usage Example:
        >>> blueprint = MatrixBlueprint(max_plies=50, num_panels=5)
        >>> # User locks Row 0 to 0° in all panels
        >>> blueprint.grid[0, :] = 0
        >>> # User locks Row 5 to 90° in Panel 1 only
        >>> blueprint.grid[5, 1] = 1
        >>>
        >>> fixed_genes = get_row_lock_vector(blueprint)
        >>> print(fixed_genes[0])   # 0 (locked to 0°)
        >>> print(fixed_genes[5])   # 1 (locked to 90°)
        >>> print(fixed_genes[10])  # -1 (free for GA)

    Conflict Detection Example:
        >>> blueprint.grid[0, 0] = 0   # Panel 0: Row 0 = 0°
        >>> blueprint.grid[0, 1] = 1   # Panel 1: Row 0 = 90°  ❌ CONFLICT!
        >>>
        >>> try:
        >>>     fixed_genes = get_row_lock_vector(blueprint)
        >>> except ValueError as e:
        >>>     print(e)  # "Lock Conflict at Row 1: Panel P1 locked to 0°, but Panel P2 locked to 90°..."
    """
    # Extract using Numba-accelerated function
    fixed_genes, has_conflict, conflict_row, panel_a, panel_b, val_a = extract_fixed_genes(
        blueprint.grid
    )

    if has_conflict:
        # Decode orientation values for error message
        orientation_map = {0: "0°", 1: "90°", 2: "+45°", 3: "-45°"}
        orient_a = orientation_map.get(val_a, str(val_a))
        val_b = blueprint.grid[conflict_row, panel_b]
        orient_b = orientation_map.get(val_b, str(val_b))

        raise ValueError(
            f"Lock Conflict Detected at Row {conflict_row + 1}:\n"
            f"  Panel P{panel_a + 1} is locked to {orient_a}\n"
            f"  Panel P{panel_b + 1} is locked to {orient_b}\n"
            f"This is physically impossible - a single ply cannot have two different fiber orientations.\n\n"
            f"Solution:\n"
            f"  1. Make both panels use the same orientation ({orient_a} or {orient_b}), OR\n"
            f"  2. Mark one panel as FORCED_EMPTY (dropped region) to allow discontinuity, OR\n"
            f"  3. Unlock one or both cells to let the GA optimize."
        )

    return fixed_genes


def get_effective_target_counts(blueprint: MatrixBlueprint) -> Dict[int, int]:
    """
    Calculate the effective target ply counts for GA optimization.

    This function counts the LOCKED plies in the blueprint and determines how many
    additional plies the GA needs to generate for each orientation.

    Args:
        blueprint: MatrixBlueprint instance

    Returns:
        Dict[int, int]: Effective target counts {0: n, 90: n, 45: n, -45: n}
            - These are the MINIMUM counts needed to satisfy all locks
            - The GA can add more FREE plies as needed for balance/symmetry

    Usage Example:
        >>> blueprint = MatrixBlueprint(max_plies=40, num_panels=3)
        >>> # User locks 10 cells to 0°, 5 cells to 90°
        >>> blueprint.grid[0:10, 0] = 0   # Panel 0: Rows 0-9 locked to 0°
        >>> blueprint.grid[0:5, 1] = 1    # Panel 1: Rows 0-4 locked to 90°
        >>>
        >>> targets = get_effective_target_counts(blueprint)
        >>> # {0: 10, 90: 5, 45: 0, -45: 0}
        >>>
        >>> # Now GA must generate at least 10x 0° and 5x 90° plies
        >>> # Plus additional plies to meet balance/symmetry rules
    """
    from core.matrix_model import get_orientation_counts

    # Count all locked cells in the grid
    count_0, count_90, count_45, count_m45 = get_orientation_counts(blueprint.grid)

    return {
        0: count_0,
        90: count_90,
        45: count_45,
        -45: count_m45
    }


def get_mutable_indices(fixed_genes: np.ndarray) -> np.ndarray:
    """
    Get indices of all FREE rows (not locked).

    Useful for mutation operations in the GA - you only want to mutate rows
    that are not locked by the user.

    Args:
        fixed_genes: Lock vector from get_row_lock_vector()

    Returns:
        np.ndarray: Array of indices where fixed_genes == -1

    Time Complexity: O(n)

    Example:
        >>> fixed_genes = np.array([0, -1, -1, 1, -1], dtype=np.int8)
        >>> get_mutable_indices(fixed_genes)
        array([1, 2, 4])  # Indices of FREE rows
    """
    return np.where(fixed_genes == -1)[0]
