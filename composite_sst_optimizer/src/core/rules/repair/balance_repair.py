"""
Balance repair operator.

Attempts to fix ±45° imbalance by flipping excess plies to their complement.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from ...constants import Angle
from ...models.laminate import Laminate


def enforce_balance(laminate: Laminate) -> Laminate:
    """
    Attempt to balance +45/-45 counts.
    
    Strategy: convert surplus off-axis plies to their complement starting
    from the mid-plane outward to minimally disturb stacking order.
    """
    deficit = laminate.get_balance_deficit()
    if deficit == 0:
        return laminate

    target_angle = Angle.DEG_45 if deficit > 0 else Angle.DEG_NEG45
    replacement = target_angle.get_complement()
    if replacement is None:
        return laminate

    new_plies = laminate.plies.copy()
    remaining = abs(deficit)

    # Iterate from mid-plane outward to minimize disruption
    indices = list(range(laminate.ply_count))
    mid = laminate.mid_plane_index
    indices.sort(key=lambda idx: abs(idx - mid))

    for idx in indices:
        if remaining == 0:
            break
        ply = new_plies[idx]
        if ply.angle == target_angle and ply.is_free:
            new_plies[idx] = ply.with_angle(replacement)
            remaining -= 1

    return Laminate(new_plies)
