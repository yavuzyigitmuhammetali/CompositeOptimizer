"""
Utility functions for angle calculations.

All angle-related helper functions are centralized here.
"""
from __future__ import annotations

from typing import Tuple
import numpy as np

from ..constants import Angle


def calculate_angle_difference(angle1: int, angle2: int) -> int:
    """
    Calculate minimum angle difference considering wrap-around.
    
    In composite design, the difference between 0° and 90° can be
    viewed as either 90° or 90° (no wrap benefit here), but for
    angles like +45° to -45°, the difference is 90°, not 270°.
    
    Args:
        angle1: First angle in degrees
        angle2: Second angle in degrees
        
    Returns:
        Minimum angle difference (0 to 90)
        
    Example:
        >>> calculate_angle_difference(0, 90)
        90
        >>> calculate_angle_difference(45, -45)
        90
        >>> calculate_angle_difference(0, 45)
        45
    """
    diff = abs(angle1 - angle2)
    return min(diff, 180 - diff)


def is_valid_transition(from_angle: Angle, to_angle: Angle,
                        max_difference: int = 45) -> bool:
    """
    Check if transition between two angles satisfies disorientation rule.
    
    Args:
        from_angle: Starting angle
        to_angle: Ending angle
        max_difference: Maximum allowed difference (default 45°)
        
    Returns:
        True if transition is valid
    """
    diff = calculate_angle_difference(from_angle.value, to_angle.value)
    return diff <= max_difference


def get_valid_next_angles(current_angle: Angle,
                          max_difference: int = 45) -> Tuple[Angle, ...]:
    """
    Get all valid angles that can follow the current angle.
    
    Args:
        current_angle: Current ply angle
        max_difference: Maximum angle change allowed
        
    Returns:
        Tuple of valid next angles
    """
    valid = []
    for angle in Angle.all_angles():
        if is_valid_transition(current_angle, angle, max_difference):
            valid.append(angle)
    return tuple(valid)


def count_consecutive_same(angles: np.ndarray) -> np.ndarray:
    """
    Count consecutive runs of same angle (vectorized).
    
    Args:
        angles: 1D numpy array of angle values
        
    Returns:
        Array of same length with run length at each position
    """
    if len(angles) == 0:
        return np.array([], dtype=np.int32)

    # Find where angle changes
    changes = np.concatenate([[True], angles[1:] != angles[:-1], [True]])
    change_indices = np.where(changes)[0]

    # Calculate run lengths
    run_lengths = np.diff(change_indices)

    # Expand back to original length
    result = np.repeat(run_lengths, run_lengths)

    return result


def find_disorientation_violations(angles: np.ndarray,
                                   max_diff: int = 45) -> np.ndarray:
    """
    Find indices where disorientation rule is violated (vectorized).
    
    Args:
        angles: 1D numpy array of angle values
        max_diff: Maximum allowed angle difference
        
    Returns:
        Array of indices where violation occurs (at the second ply)
    """
    if len(angles) < 2:
        return np.array([], dtype=np.int32)

    # Calculate differences
    diffs = np.abs(angles[1:] - angles[:-1])

    # Apply wrap-around
    diffs = np.minimum(diffs, 180 - diffs)

    # Find violations
    violations = np.where(diffs > max_diff)[0] + 1  # +1 for second ply index

    return violations
