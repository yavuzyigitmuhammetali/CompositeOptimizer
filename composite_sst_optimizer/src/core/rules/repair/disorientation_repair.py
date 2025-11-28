"""
Disorientation repair operator.

Reduces excessive angle jumps by nudging offending plies toward allowed angles.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from ...models.laminate import Laminate
from ...constants import Angle
from ...utils.angle_utils import get_valid_next_angles

if TYPE_CHECKING:
    from ...models.laminate import Laminate


def reduce_angle_jumps(laminate: Laminate, max_angle_change: int) -> Laminate:
    """
    Adjust plies with excessive angle transitions.
    
    Strategy: for each violating transition, change the later ply to the
    closest valid angle that respects max_angle_change, if the ply is free.
    """
    new_laminate = laminate.copy()

    for i in range(1, new_laminate.ply_count):
        prev_angle = new_laminate[i - 1].angle
        curr_ply = new_laminate[i]
        if not curr_ply.is_free:
            continue

        valid_angles = get_valid_next_angles(prev_angle, max_angle_change)
        if curr_ply.angle not in valid_angles and valid_angles:
            # Choose angle with minimal change from current to reduce churn
            best_angle = min(valid_angles, key=lambda a: abs(a.value - curr_ply.angle.value))
            new_laminate = new_laminate.with_ply_at(i, best_angle)

    return new_laminate
