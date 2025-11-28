"""
Symmetry repair operator.

Attempts to restore laminate symmetry by mirroring the first half
onto the second half. This operator is intentionally conservative.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...models.laminate import Laminate


def enforce_symmetry(laminate: Laminate) -> Laminate:
    """
    Return a symmetric laminate by mirroring the first half.
    
    If the laminate is already symmetric, it is returned unchanged.
    """
    if laminate.is_symmetric():
        return laminate
    return laminate.mirror_from_half()
