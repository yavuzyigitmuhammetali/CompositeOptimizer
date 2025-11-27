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
from typing import Dict, Tuple, Optional, Any, Sequence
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

# Mapping utilities for converting between UI lock codes and physical angles
ANGLE_TO_CODE = {0: LOCKED_0, 90: LOCKED_90, 45: LOCKED_45, -45: LOCKED_M45}
CODE_TO_ANGLE = {int(v): k for k, v in ANGLE_TO_CODE.items()}


# ============================================================================
# MASTER PLY DATA MODEL
# ============================================================================

class MasterSequence:
    """
    Represents the global stacking sequence at the thickest location.

    Attributes:
        angles: 1D array of ply angles (degrees) with dtype=np.int8
        fixed_mask: Boolean mask of same length. True = user-locked/immutable.
    """
    ALLOWED_ANGLES = np.array([0, 90, 45, -45], dtype=np.int8)

    def __init__(self, angles: np.ndarray, fixed_mask: Optional[np.ndarray] = None) -> None:
        angles_arr = np.asarray(angles, dtype=np.int8)
        if angles_arr.ndim != 1:
            raise ValueError(f"MasterSequence expects 1D array, got shape {angles_arr.shape}")

        if not np.isin(angles_arr, self.ALLOWED_ANGLES).all():
            raise ValueError(
                "MasterSequence contains invalid angles. "
                "Allowed values: 0, 90, 45, -45 degrees."
            )

        if fixed_mask is None:
            fixed_mask = np.zeros_like(angles_arr, dtype=bool)
        else:
            fixed_mask = np.asarray(fixed_mask, dtype=bool)

        if fixed_mask.shape != angles_arr.shape:
            raise ValueError(
                f"Fixed mask shape {fixed_mask.shape} does not match angles {angles_arr.shape}"
            )

        self.angles = angles_arr
        self.fixed_mask = fixed_mask

    # ----------------------------------------------------------------------
    # Construction helpers
    # ----------------------------------------------------------------------
    @classmethod
    def empty(cls, max_plies: int, default_angle: int = 0) -> "MasterSequence":
        """
        Create an unlocked master sequence filled with a default angle.
        """
        if default_angle not in CODE_TO_ANGLE.values():
            raise ValueError(f"Invalid default angle {default_angle}. Use 0, 90, 45, or -45.")
        angles = np.full(max_plies, np.int8(default_angle), dtype=np.int8)
        fixed_mask = np.zeros(max_plies, dtype=bool)
        return cls(angles, fixed_mask)

    @classmethod
    def from_fixed_genes(cls, fixed_genes: np.ndarray, fallback_angle: int = 0) -> "MasterSequence":
        """
        Build from legacy fixed_genes array (-1 free, 0-3 locked).
        """
        fixed_arr = np.asarray(fixed_genes, dtype=np.int8)
        if fixed_arr.ndim != 1:
            raise ValueError(f"fixed_genes must be 1D, got {fixed_arr.shape}")

        if fallback_angle not in CODE_TO_ANGLE.values():
            raise ValueError(f"Invalid fallback angle {fallback_angle}.")

        angles = np.full_like(fixed_arr, np.int8(fallback_angle))
        fixed_mask = np.zeros_like(fixed_arr, dtype=bool)

        for idx, val in enumerate(fixed_arr):
            if val == -1:
                continue
            if val not in CODE_TO_ANGLE:
                raise ValueError(f"Invalid lock code {val} at index {idx}.")
            angles[idx] = np.int8(CODE_TO_ANGLE[int(val)])
            fixed_mask[idx] = True

        return cls(angles, fixed_mask)

    @classmethod
    def from_blueprint(cls, blueprint: "MatrixBlueprint", default_angle: int = 0) -> "MasterSequence":
        """
        Collapse panel-level locks into a single master sequence.

        Raises ValueError immediately on physically impossible locks (same ply
        locked to different angles in different panels).
        """
        if default_angle not in CODE_TO_ANGLE.values():
            raise ValueError(f"Invalid default angle {default_angle}. Use 0, 90, 45, or -45.")

        angles = np.full(blueprint.max_plies, np.int8(default_angle), dtype=np.int8)
        fixed_mask = np.zeros(blueprint.max_plies, dtype=bool)

        for row in range(blueprint.max_plies):
            row_vals = blueprint.grid[row, :]
            # Only consider explicit locks (0-3). FREE/-1 and FORCED_EMPTY/-2 are ignored here.
            locked_vals = row_vals[(row_vals >= 0)]
            unique_vals = np.unique(locked_vals)
            if len(unique_vals) == 0:
                continue
            if len(unique_vals) > 1:
                raise ValueError(
                    f"Conflicting locks detected for ply {row + 1}: "
                    f"{[CODE_TO_ANGLE.get(int(v), v) for v in unique_vals]}"
                )

            lock_code = int(unique_vals[0])
            if lock_code not in CODE_TO_ANGLE:
                raise ValueError(f"Unsupported lock code {lock_code} in blueprint.")
            angles[row] = np.int8(CODE_TO_ANGLE[lock_code])
            fixed_mask[row] = True

        return cls(angles, fixed_mask)

    # ----------------------------------------------------------------------
    # Properties and utilities
    # ----------------------------------------------------------------------
    @property
    def max_plies(self) -> int:
        return int(self.angles.shape[0])

    @property
    def mutable_indices(self) -> np.ndarray:
        """Indices that are free to mutate."""
        return np.where(~self.fixed_mask)[0]

    def lock(self, idx: int, angle: int) -> None:
        """Lock a specific ply index to an angle, enforcing consistency."""
        if angle not in CODE_TO_ANGLE.values():
            raise ValueError(f"Invalid angle {angle}. Use 0, 90, 45, or -45.")
        if idx < 0 or idx >= self.max_plies:
            raise IndexError(f"Ply index {idx} out of bounds for {self.max_plies} plies.")
        existing_locked = self.fixed_mask[idx]
        if existing_locked and self.angles[idx] != angle:
            raise ValueError(
                f"Conflicting lock for ply {idx}: {self.angles[idx]}° vs requested {angle}°"
            )
        self.angles[idx] = np.int8(angle)
        self.fixed_mask[idx] = True

    def to_fixed_gene_array(self) -> np.ndarray:
        """
        Export to legacy fixed_genes format (-1 free, 0-3 locked).
        """
        encoded = np.full(self.max_plies, np.int8(-1), dtype=np.int8)
        for idx, locked in enumerate(self.fixed_mask):
            if locked:
                encoded[idx] = np.int8(ANGLE_TO_CODE[int(self.angles[idx])])
        return encoded


class PriorityVector:
    """
    Global drop-order vector. Lower values are dropped first.

    Surface plies are automatically biased to high priority to prevent early
    removal.

    Symmetry Mode (Phase 11 - "Hemi-Helix"):
    - When symmetry_mode=True, stores half-length priority vector
    - Represents priorities for symmetric pairs {i, N-1-i}
    - Guarantees topological symmetry by construction (drops entire pairs)
    - Reduces search space from N! to (N/2)!
    """

    def __init__(
        self,
        values: Sequence[float],
        surface_priority: float = 1.0,
        symmetry_mode: bool = False,
        full_size: Optional[int] = None
    ) -> None:
        arr = np.asarray(values, dtype=np.float64)
        if arr.ndim != 1:
            raise ValueError(f"PriorityVector expects 1D array, got shape {arr.shape}")
        if np.any(np.isnan(arr)):
            raise ValueError("PriorityVector cannot contain NaN values.")

        # Clamp to [0, 1]
        arr = np.clip(arr, 0.0, 1.0)

        self.symmetry_mode = symmetry_mode

        if symmetry_mode:
            # Half-Vector mode: Store half-size array for symmetric pairs
            if full_size is None:
                raise ValueError("full_size must be provided when symmetry_mode=True")
            self.full_size = full_size
            expected_half = (full_size + 1) // 2  # Ceiling division
            if len(arr) != expected_half:
                raise ValueError(
                    f"In symmetry mode, values must have length ⌈full_size/2⌉ = {expected_half}, "
                    f"got {len(arr)}"
                )
            self.values = arr
        else:
            # Full-Vector mode: Store full-size array
            self.full_size = len(arr)
            self.values = arr

        self.apply_surface_bias(surface_priority)

    @property
    def max_plies(self) -> int:
        """Return the full size (original max_plies)."""
        return int(self.full_size)

    def expand(self) -> np.ndarray:
        """
        Return the full-length priority array.

        In symmetry mode, mirrors the half-vector to create full vector:
        - For even N: [h0, h1, ..., h_{N/2-1}] -> [h0, h1, ..., h_{N/2-1}, h_{N/2-1}, ..., h1, h0]
        - For odd N: [h0, h1, ..., h_{N/2}] -> [h0, h1, ..., h_{N/2-1}, h_{N/2}, h_{N/2-1}, ..., h1, h0]
                     (center element is not duplicated)

        Returns:
            np.ndarray: Full-length priority vector of size self.full_size
        """
        if not self.symmetry_mode:
            return self.values.copy()

        # Symmetry mode: Mirror the half-vector
        N = self.full_size
        half_size = len(self.values)

        if N % 2 == 0:
            # Even length: mirror exactly
            # [h0, h1, ..., h_{N/2-1}] -> [h0, h1, ..., h_{N/2-1}, h_{N/2-1}, ..., h1, h0]
            full = np.concatenate([self.values, self.values[::-1]])
        else:
            # Odd length: center element is not duplicated
            # [h0, h1, ..., h_{N/2}] -> [h0, h1, ..., h_{N/2-1}, h_{N/2}, h_{N/2-1}, ..., h1, h0]
            center_idx = half_size - 1
            full = np.concatenate([
                self.values[:center_idx],  # First half (excluding center)
                [self.values[center_idx]],  # Center element (once)
                self.values[:center_idx][::-1]  # Mirror of first half
            ])

        return full

    def apply_surface_bias(self, surface_priority: float = 1.0) -> None:
        """
        Force surface plies (first/last) to high priority to avoid early drops.

        In symmetry mode, only updates the first element of the half-vector
        (which represents the surface pair {0, N-1}).
        """
        if len(self.values) == 0:
            return
        high = float(surface_priority)

        if self.symmetry_mode:
            # In symmetry mode, first element of half-vector represents surface pair {0, N-1}
            self.values[0] = max(high, self.values[0])
        else:
            # In full mode, update both surface plies
            self.values[0] = max(high, self.values[0])
            self.values[-1] = max(high, self.values[-1])

    @classmethod
    def center_out(
        cls,
        max_plies: int,
        surface_priority: float = 1.0,
        core_priority: float = 0.1,
        symmetry_mode: bool = False
    ) -> "PriorityVector":
        """
        Create a center-out heuristic vector (surfaces high, core low).

        In symmetry mode, generates priorities for half-vector representing
        symmetric pairs. The distribution is monotonically increasing from
        center to surface, ensuring outer pairs have higher priority.

        Args:
            max_plies: Full size of the master sequence
            surface_priority: Priority for surface plies (default 1.0)
            core_priority: Priority for core plies (default 0.1)
            symmetry_mode: If True, generate half-size vector for symmetric pairs

        Returns:
            PriorityVector: Configured priority vector
        """
        if max_plies <= 0:
            raise ValueError("max_plies must be positive.")

        if symmetry_mode:
            # Generate half-size vector for symmetric pairs
            half_size = (max_plies + 1) // 2

            # Create monotonically increasing priorities from center to surface
            # Index 0 (outermost pair) gets highest priority (surface_priority)
            # Index half_size-1 (center/innermost pair) gets lowest priority (core_priority)
            positions = np.linspace(1.0, 0.0, half_size)  # 1.0 at surface, 0.0 at center
            span = max(surface_priority - core_priority, 0.0)
            values = core_priority + span * positions
            values = np.clip(values, 0.0, 1.0)

            return cls(
                values,
                surface_priority=surface_priority,
                symmetry_mode=True,
                full_size=max_plies
            )
        else:
            # Generate full-size vector (original behavior)
            # Distance from surface normalized to [0, 1]
            positions = np.abs(np.linspace(-1.0, 1.0, max_plies))
            # positions: 1 at surfaces, 0 at center
            span = max(surface_priority - core_priority, 0.0)
            values = core_priority + span * positions
            values = np.clip(values, 0.0, 1.0)
            return cls(values, surface_priority=surface_priority)


# ============================================================================
# SOLVER CONFIGURATION (CONFIG-AS-DATA FOR NUMBA COMPATIBILITY)
# ============================================================================

class SolverConfiguration:
    """
    Configuration container for solver penalty weights.

    Design rationale:
    - Stores weights as contiguous np.float64 array for Numba JIT
    - Index constants allow array access without dict overhead
    - Avoids JIT recompilation when weights change
    - Uses lexicographic tuple comparison (-hard, -soft), so magnitude doesn't matter

    Hard Penalties (weight = 1.0, counts violations):
    - Symmetry, Balance, 10%, Disorientation, Contiguity, Target Counts
    - Damage Tolerance (DamTol), Covering, Delta-N

    Soft Penalties (weight = 1.0, aesthetic preferences):
    - Grouping, Staggering
    """

    # Index constants for array access (Numba-compatible)
    IDX_SYMMETRY = 0
    IDX_BALANCE = 1
    IDX_TEN_PERCENT = 2
    IDX_DISORIENTATION = 3
    IDX_CONTIGUITY = 4
    IDX_TARGET_COUNTS = 5
    IDX_GROUPING = 6
    IDX_STAGGERING = 7
    IDX_DAMTOL = 8        # Damage Tolerance (surface plies not 0°)
    IDX_COVERING = 9      # Covering rule (master surface plies kept)
    IDX_DELTAN = 10       # Delta-N rule (thickness gradation)
    NUM_WEIGHTS = 11

    def __init__(
        self,
        symmetry_weight: float = 1.0,
        balance_weight: float = 1.0,
        ten_percent_weight: float = 1.0,
        disorientation_weight: float = 1.0,
        contiguity_weight: float = 1.0,
        target_counts_weight: float = 1.0,
        grouping_weight: float = 1.0,
        staggering_weight: float = 1.0,
        damtol_weight: float = 1.0,
        covering_weight: float = 1.0,
        deltan_weight: float = 1.0,
    ) -> None:
        """
        Initialize solver configuration with penalty weights.

        Args:
            symmetry_weight: Master sequence mirror penalty
            balance_weight: |+45° - -45°| penalty per panel
            ten_percent_weight: Min fraction violation penalty
            disorientation_weight: Angle jump > 45° penalty
            contiguity_weight: Max run length penalty
            target_counts_weight: Per-panel angle target deviation
            grouping_weight: ±45° pairing penalty (soft)
            staggering_weight: Drop clustering penalty (soft)
            damtol_weight: Damage tolerance (surface not 0°) (hard)
            covering_weight: Covering rule (master surface kept) (hard)
            deltan_weight: Delta-N thickness gradation (hard)
        """
        self.symmetry_weight = float(symmetry_weight)
        self.balance_weight = float(balance_weight)
        self.ten_percent_weight = float(ten_percent_weight)
        self.disorientation_weight = float(disorientation_weight)
        self.contiguity_weight = float(contiguity_weight)
        self.target_counts_weight = float(target_counts_weight)
        self.grouping_weight = float(grouping_weight)
        self.staggering_weight = float(staggering_weight)
        self.damtol_weight = float(damtol_weight)
        self.covering_weight = float(covering_weight)
        self.deltan_weight = float(deltan_weight)

    def to_array(self) -> np.ndarray:
        """
        Export weights as contiguous float64 array for Numba kernels.

        Returns:
            np.ndarray: shape (NUM_WEIGHTS,), dtype=float64, C-contiguous
        """
        return np.array([
            self.symmetry_weight,
            self.balance_weight,
            self.ten_percent_weight,
            self.disorientation_weight,
            self.contiguity_weight,
            self.target_counts_weight,
            self.grouping_weight,
            self.staggering_weight,
            self.damtol_weight,
            self.covering_weight,
            self.deltan_weight,
        ], dtype=np.float64)

    @classmethod
    def from_rule_config(cls, config: Any) -> 'SolverConfiguration':
        """
        Create SolverConfiguration from legacy RuleConfig.

        Maps boolean flags to hard penalties (1.0) vs disabled (0.0).
        Uses lexicographic tuple comparison, so magnitude doesn't matter - only enabled/disabled.

        Args:
            config: RuleConfig object with boolean rule flags

        Returns:
            SolverConfiguration: Configured instance
        """
        return cls(
            symmetry_weight=1.0 if getattr(config, 'symmetry_enforced', False) else 0.0,
            balance_weight=1.0 if getattr(config, 'balance_enforced', False) else 0.0,
            ten_percent_weight=1.0 if getattr(config, 'ten_percent_rule', False) else 0.0,
            disorientation_weight=1.0 if getattr(config, 'disorientation_rule', False) else 0.0,
            contiguity_weight=1.0 if getattr(config, 'max_contiguity', 0) > 0 else 0.0,
            target_counts_weight=1.0,  # Always enabled in advanced solver
            grouping_weight=1.0,       # Soft penalty
            staggering_weight=1.0,     # Soft penalty
            damtol_weight=1.0,         # Always enabled (aerospace requirement)
            covering_weight=1.0,       # Always enabled (aerospace requirement)
            deltan_weight=1.0,         # Always enabled (aerospace requirement)
        )

    def __repr__(self) -> str:
        """String representation for debugging."""
        return (
            f"SolverConfiguration(hard=[{self.symmetry_weight:.0e}, {self.balance_weight:.0e}, "
            f"{self.ten_percent_weight:.0e}, {self.disorientation_weight:.0e}, "
            f"{self.contiguity_weight:.0e}, {self.target_counts_weight:.0e}, "
            f"{self.damtol_weight:.0e}, {self.covering_weight:.0e}, {self.deltan_weight:.0e}], "
            f"soft=[{self.grouping_weight:.1f}, {self.staggering_weight:.1f}])"
        )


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
        new_blueprint.panel_ply_counts = self.panel_ply_counts.copy()
        return new_blueprint

    def __repr__(self) -> str:
        """String representation for debugging."""
        stats = self.get_statistics()
        return (
            f"MatrixBlueprint(plies={self.max_plies}, panels={self.num_panels}, "
            f"locked={stats['locked_cells']}, free={stats['free_cells']})"
        )
