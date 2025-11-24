"""
Visual Matrix Designer - Core Data Model (The Brain)

This module provides the high-performance data structure for the Visual Matrix Designer (VMD).
Uses NumPy arrays with sentinel values to represent ply orientations and states across panels.

Performance Target: Handle 200 rows x 100 columns (20,000 cells) at 60 FPS.
Memory Layout: Single int8 NumPy array for cache-friendly access patterns.

Author: Boeing Composite Optimizer Team
"""

from __future__ import annotations

from enum import IntEnum
from typing import Dict, Tuple, Optional, Any
import numpy as np
from numba import njit


# ============================================================================
# SENTINEL VALUES - Cell State Encoding
# ============================================================================

class CellState(IntEnum):
    """
    Enumeration of all possible cell states in the matrix.

    Encoded as int8 values for memory efficiency and Numba compatibility.
    Negative values indicate non-material states, non-negative values indicate
    locked orientations.
    """
    FREE = -1           # Empty cell, free for GA optimization (White)
    FORCED_EMPTY = -2   # Void/dropped region, no material allowed (Dark Grey)
    LOCKED_0 = 0        # Locked to 0° orientation (Red)
    LOCKED_90 = 1       # Locked to 90° orientation (Blue)
    LOCKED_45 = 2       # Locked to +45° orientation (Yellow)
    LOCKED_M45 = 3      # Locked to -45° orientation (Green)


# Module-level constants for backward compatibility
FREE = CellState.FREE
FORCED_EMPTY = CellState.FORCED_EMPTY
LOCKED_0 = CellState.LOCKED_0
LOCKED_90 = CellState.LOCKED_90
LOCKED_45 = CellState.LOCKED_45
LOCKED_M45 = CellState.LOCKED_M45

# Valid cell states for validation
VALID_STATES = frozenset([
    FREE, FORCED_EMPTY, LOCKED_0, LOCKED_90, LOCKED_45, LOCKED_M45
])


# ============================================================================
# NUMBA-ACCELERATED HELPER FUNCTIONS
# ============================================================================

@njit(cache=True)
def is_locked_state(value: int) -> bool:
    """
    Check if a cell value represents a locked orientation state.

    Numba-compiled for ultra-fast state queries during paint operations.

    Args:
        value: Cell state value from the grid

    Returns:
        bool: True if the cell is locked to a specific orientation (0°, 90°, ±45°)

    Time Complexity: O(1)
    """
    return 0 <= value <= 3


@njit(cache=True)
def is_free_state(value: int) -> bool:
    """
    Check if a cell is in the FREE state (available for GA optimization).

    Args:
        value: Cell state value from the grid

    Returns:
        bool: True if the cell is FREE (-1)

    Time Complexity: O(1)
    """
    return value == -1


@njit(cache=True)
def is_empty_state(value: int) -> bool:
    """
    Check if a cell is in the FORCED_EMPTY state (void/dropped region).

    Args:
        value: Cell state value from the grid

    Returns:
        bool: True if the cell is FORCED_EMPTY (-2)

    Time Complexity: O(1)
    """
    return value == -2


@njit(cache=True)
def count_locked_cells(grid: np.ndarray) -> int:
    """
    Count the total number of locked cells in the entire grid.

    Numba-compiled for high-performance batch operations.

    Args:
        grid: 2D NumPy array of shape (max_plies, num_panels) with dtype=int8

    Returns:
        int: Total count of locked cells (values 0-3)

    Time Complexity: O(n*m) where n=rows, m=cols
    """
    count = 0
    rows, cols = grid.shape
    for i in range(rows):
        for j in range(cols):
            if is_locked_state(grid[i, j]):
                count += 1
    return count


@njit(cache=True)
def get_orientation_counts(grid: np.ndarray) -> Tuple[int, int, int, int]:
    """
    Count occurrences of each locked orientation in the grid.

    Args:
        grid: 2D NumPy array of shape (max_plies, num_panels) with dtype=int8

    Returns:
        Tuple[int, int, int, int]: Counts of (0°, 90°, +45°, -45°) respectively

    Time Complexity: O(n*m) where n=rows, m=cols
    """
    count_0 = 0
    count_90 = 0
    count_45 = 0
    count_m45 = 0

    rows, cols = grid.shape
    for i in range(rows):
        for j in range(cols):
            val = grid[i, j]
            if val == 0:
                count_0 += 1
            elif val == 1:
                count_90 += 1
            elif val == 2:
                count_45 += 1
            elif val == 3:
                count_m45 += 1

    return (count_0, count_90, count_45, count_m45)


@njit(cache=True)
def validate_grid_values(grid: np.ndarray) -> bool:
    """
    Validate that all grid values are within the valid state range.

    Args:
        grid: 2D NumPy array to validate

    Returns:
        bool: True if all values are valid, False otherwise

    Time Complexity: O(n*m) where n=rows, m=cols
    """
    rows, cols = grid.shape
    for i in range(rows):
        for j in range(cols):
            val = grid[i, j]
            # Valid range: -2 (FORCED_EMPTY) to 3 (LOCKED_M45)
            if val < -2 or val > 3:
                return False
    return True


@njit(cache=True)
def check_ply_continuity(grid: np.ndarray) -> Tuple[bool, int, int, int, int]:
    """
    Check physical continuity rule: a ply cannot change orientation between adjacent panels.

    This is "The Bouncer" - prevents physically impossible manufacturing scenarios where
    a single ply would have different fiber orientations in adjacent panels without a drop.

    Rule: For every row i and adjacent panels p, p+1:
        IF grid[i,p] is NOT empty AND grid[i,p+1] is NOT empty
        THEN grid[i,p] MUST EQUAL grid[i,p+1]

    Args:
        grid: 2D NumPy array of shape (max_plies, num_panels)

    Returns:
        Tuple[bool, int, int, int, int]: (is_valid, violating_row, panel_a, val_a, val_b)
            - If valid: (True, -1, -1, -1, -1)
            - If invalid: (False, row_idx, panel_idx, value_at_p, value_at_p+1)

    Time Complexity: O(n*m) where n=rows, m=cols
    """
    rows, cols = grid.shape

    for i in range(rows):
        for j in range(cols - 1):  # Check adjacent pairs
            val_current = grid[i, j]
            val_next = grid[i, j + 1]

            # Skip if either cell is FORCED_EMPTY (-2) - drops are allowed
            if val_current == -2 or val_next == -2:
                continue

            # Skip if either cell is FREE (-1) - not yet defined
            if val_current == -1 or val_next == -1:
                continue

            # Both cells are locked (0-3) and must match
            if val_current != val_next:
                # Violation found!
                return False, i, j, val_current, val_next

    return True, -1, -1, -1, -1


@njit(cache=True)
def check_panel_target_constraints(
    grid: np.ndarray,
    panel_idx: int,
    target_0: int,
    target_90: int,
    target_45: int,
    target_m45: int
) -> Tuple[bool, int, int, int]:
    """
    Check numeric consistency for a single panel: locked cells cannot exceed target counts.

    Rule: For each orientation, count(locked cells) <= target_count (if target > 0)

    Args:
        grid: 2D NumPy array
        panel_idx: Panel column index to check
        target_0: Target count for 0° orientation (0 = no constraint)
        target_90: Target count for 90° orientation
        target_45: Target count for +45° orientation
        target_m45: Target count for -45° orientation

    Returns:
        Tuple[bool, int, int, int]: (is_valid, violating_orientation, locked_count, target_count)
            - If valid: (True, -1, 0, 0)
            - If invalid: (False, orientation_value, actual_count, target_count)

    Time Complexity: O(n) where n=rows
    """
    rows, cols = grid.shape

    if panel_idx < 0 or panel_idx >= cols:
        return True, -1, 0, 0

    # Count locked cells per orientation in this panel
    count_0 = 0
    count_90 = 0
    count_45 = 0
    count_m45 = 0

    for i in range(rows):
        val = grid[i, panel_idx]
        if val == 0:
            count_0 += 1
        elif val == 1:
            count_90 += 1
        elif val == 2:
            count_45 += 1
        elif val == 3:
            count_m45 += 1

    # Check constraints (only if target > 0)
    if target_0 > 0 and count_0 > target_0:
        return False, 0, count_0, target_0

    if target_90 > 0 and count_90 > target_90:
        return False, 1, count_90, target_90

    if target_45 > 0 and count_45 > target_45:
        return False, 2, count_45, target_45

    if target_m45 > 0 and count_m45 > target_m45:
        return False, 3, count_m45, target_m45

    return True, -1, 0, 0


# ============================================================================
# MAIN DATA MODEL CLASS
# ============================================================================

class MatrixBlueprint:
    """
    Core data structure for the Visual Matrix Designer.

    This class manages the high-performance NumPy-backed grid that stores the
    ply orientation blueprint. It provides validation, serialization, and
    constraint management capabilities.

    Attributes:
        grid: NumPy array of shape (max_plies, num_panels) with dtype=int8
        max_plies: Maximum number of plies (rows)
        num_panels: Number of panels (columns)
        target_counts: Dictionary for storing numeric constraints (future use)

    Performance Characteristics:
        - Memory: ~20KB for 200x100 grid (int8 array)
        - Access Time: O(1) for single cell read/write
        - Cache-Friendly: Contiguous memory layout for vectorized operations
    """

    def __init__(self, max_plies: int, num_panels: int) -> None:
        """
        Initialize the matrix blueprint with specified dimensions.

        Args:
            max_plies: Maximum number of plies (rows), typically 50-200
            num_panels: Number of panels (columns), typically 10-100

        Raises:
            ValueError: If dimensions are invalid (non-positive or too large)

        Time Complexity: O(n*m) for array initialization
        """
        # Validate inputs
        if max_plies <= 0 or num_panels <= 0:
            raise ValueError(
                f"Dimensions must be positive. Got max_plies={max_plies}, "
                f"num_panels={num_panels}"
            )

        if max_plies > 1000 or num_panels > 1000:
            raise ValueError(
                f"Dimensions exceed safety limits (1000x1000). "
                f"Got max_plies={max_plies}, num_panels={num_panels}"
            )

        self.max_plies = max_plies
        self.num_panels = num_panels

        # Initialize grid with FREE state (default: all cells available for GA)
        self.grid = np.full(
            (max_plies, num_panels),
            FREE,
            dtype=np.int8
        )

        # Target counts for orientation constraints (e.g., "Panel 1 needs 10x 0° plies")
        # Format: {(panel_idx, orientation): target_count}
        self.target_counts: Dict[Tuple[int, int], int] = {}
        # Target ply counts per panel (used by VMD/DropManager). Default: full height.
        self.panel_ply_counts: Dict[int, int] = {
            panel_idx: max_plies for panel_idx in range(num_panels)
        }

    def get_max_panel_height(self) -> int:
        """
        Return the maximum panel ply count currently defined.

        Defaults to max_plies if panel_ply_counts is empty.
        """
        if not self.panel_ply_counts:
            return self.max_plies
        return max(self.panel_ply_counts.values())

    def validate(self) -> Tuple[bool, Optional[str]]:
        """
        Validate the integrity of the grid data with engineering physics checks.

        Checks:
            1. All values are within valid state range (-2 to 3)
            2. Grid shape matches expected dimensions
            3. Grid dtype is int8
            4. Physical Continuity Rule (no "floating plies")
            5. Numeric Consistency Rule (locked cells don't exceed targets)

        Returns:
            Tuple[bool, Optional[str]]: (is_valid, error_message)
                - (True, None) if validation passes
                - (False, "error description") if validation fails

        Time Complexity: O(n*m) for full grid scan
        """
        # ===== BASIC DATA INTEGRITY CHECKS =====

        # Check shape
        expected_shape = (self.max_plies, self.num_panels)
        if self.grid.shape != expected_shape:
            return False, (
                f"Grid shape mismatch. Expected {expected_shape}, "
                f"got {self.grid.shape}"
            )

        # Check dtype
        if self.grid.dtype != np.int8:
            return False, f"Grid dtype must be int8, got {self.grid.dtype}"

        # Check all values are valid (using Numba-accelerated function)
        if not validate_grid_values(self.grid):
            return False, (
                "Grid contains invalid state values. "
                "Valid range: -2 (FORCED_EMPTY) to 3 (LOCKED_M45)"
            )

        # ===== ENGINEERING PHYSICS CHECKS =====

        # Check 1: Physical Continuity Rule (The "Floating Ply" Check)
        is_continuous, viol_row, viol_panel, val_a, val_b = check_ply_continuity(self.grid)

        if not is_continuous:
            # Map values to orientation labels
            orientation_map = {0: "0°", 1: "90°", 2: "+45°", 3: "-45°"}
            orient_a = orientation_map.get(val_a, str(val_a))
            orient_b = orientation_map.get(val_b, str(val_b))

            return False, (
                f"Physical Continuity Violation (Row {viol_row + 1}): "
                f"Ply cannot change orientation between adjacent panels without a drop. "
                f"Panel {viol_panel + 1} is {orient_a}, but Panel {viol_panel + 2} is {orient_b}. "
                f"Solution: Either make both panels the same orientation, or mark one as FORCED_EMPTY (dropped)."
            )

        # Check 2: Numeric Consistency Rule (The "Over-constraint" Check)
        # Check each panel that has target constraints defined
        orientation_map = {0: "0°", 1: "90°", 2: "+45°", 3: "-45°"}

        for panel_idx in range(self.num_panels):
            # Get target counts for this panel (default to 0 = no constraint)
            target_0 = self.target_counts.get((panel_idx, 0), 0)
            target_90 = self.target_counts.get((panel_idx, 1), 0)
            target_45 = self.target_counts.get((panel_idx, 2), 0)
            target_m45 = self.target_counts.get((panel_idx, 3), 0)

            # Check constraints
            is_valid, viol_orient, locked_count, target_count = check_panel_target_constraints(
                self.grid, panel_idx, target_0, target_90, target_45, target_m45
            )

            if not is_valid:
                orient_label = orientation_map.get(viol_orient, str(viol_orient))
                return False, (
                    f"Target Constraint Violation (Panel {panel_idx + 1}, {orient_label}): "
                    f"Locked cells ({locked_count}) exceed target count ({target_count}). "
                    f"Solution: Either unlock some cells or increase the target count."
                )

        return True, None

    def get_statistics(self) -> Dict[str, Any]:
        """
        Compute comprehensive statistics about the current grid state.

        Returns:
            Dict[str, Any]: Statistics including:
                - total_cells: Total number of cells
                - locked_cells: Count of locked cells
                - free_cells: Count of FREE cells
                - empty_cells: Count of FORCED_EMPTY cells
                - orientation_counts: Dict of {angle: count}
                - percent_locked: Percentage of locked cells

        Time Complexity: O(n*m) - single pass through grid
        """
        total_cells = self.max_plies * self.num_panels

        # Count locked cells and orientations (Numba-accelerated)
        locked_count = count_locked_cells(self.grid)
        count_0, count_90, count_45, count_m45 = get_orientation_counts(self.grid)

        # Count non-locked states
        free_count = np.sum(self.grid == FREE)
        empty_count = np.sum(self.grid == FORCED_EMPTY)

        return {
            "total_cells": total_cells,
            "locked_cells": locked_count,
            "free_cells": int(free_count),
            "empty_cells": int(empty_count),
            "orientation_counts": {
                "0°": count_0,
                "90°": count_90,
                "+45°": count_45,
                "-45°": count_m45
            },
            "percent_locked": (locked_count / total_cells * 100) if total_cells > 0 else 0.0
        }

    def reset(self) -> None:
        """
        Reset all cells to FREE state.

        Time Complexity: O(1) - uses NumPy's optimized fill operation
        """
        self.grid.fill(FREE)
        self.target_counts.clear()

    def copy(self) -> MatrixBlueprint:
        """
        Create a deep copy of this blueprint.

        Returns:
            MatrixBlueprint: New instance with copied grid data

        Time Complexity: O(n*m) for array copy
        """
        new_blueprint = MatrixBlueprint(self.max_plies, self.num_panels)
        new_blueprint.grid = self.grid.copy()
        new_blueprint.target_counts = self.target_counts.copy()
        return new_blueprint

    def __repr__(self) -> str:
        """String representation for debugging."""
        stats = self.get_statistics()
        return (
            f"MatrixBlueprint(plies={self.max_plies}, panels={self.num_panels}, "
            f"locked={stats['locked_cells']}, free={stats['free_cells']})"
        )
