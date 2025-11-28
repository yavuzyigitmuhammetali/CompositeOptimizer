"""
Contiguity repair operator.

Splits long runs of identical angles by swapping in adjacent free plies.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from ...models.laminate import Laminate
from ...constants import Angle

if TYPE_CHECKING:
    from ...models.laminate import Laminate


def break_long_runs(laminate: Laminate, max_consecutive: int) -> Laminate:
    """
    Attempt to split runs longer than max_consecutive.
    
    Strategy: scan from outer surfaces inward; when a run exceeds limit,
    swap with nearest free ply of a different angle.
    """
    runs = laminate.get_consecutive_runs()
    new_laminate = laminate.copy()

    for angle, start, length in runs:
        if length <= max_consecutive:
            continue

        # Identify candidate indices within the run to adjust
        for offset in range(length - max_consecutive):
            idx = start + max_consecutive + offset
            # Find a replacement ply outside the run
            replacement_idx = _find_replacement_index(new_laminate, idx, angle)
            if replacement_idx is not None:
                new_laminate = new_laminate.swap_plies(idx, replacement_idx)
                break  # Recompute runs on next pass if needed

    return new_laminate


def _find_replacement_index(laminate: Laminate, run_index: int, angle: Angle) -> int | None:
    """
    Find nearest free ply with different angle to swap with run_index.
    """
    for delta in range(1, laminate.ply_count):
        for candidate in (run_index - delta, run_index + delta):
            if 0 <= candidate < laminate.ply_count:
                ply = laminate[candidate]
                if ply.is_free and ply.angle != angle:
                    return candidate
    return None
