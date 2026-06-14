from __future__ import annotations

from typing import List, Sequence

from sst.version import APP_VERSION as __version__


def generate_staggered_drop_mask(T: Sequence[int]) -> List[List[bool]]:
    """Generate a simple monotone DROP mask (active=True, drop=False).

    This is a deterministic helper that produces contiguous active plies from the
    surface (top rows) down to each panel's thickness.
    """
    t_list = [max(0, int(v)) for v in T]
    r_full = max(t_list, default=0)
    p = len(t_list)
    mask: List[List[bool]] = []
    for r in range(r_full):
        row = []
        for i in range(p):
            row.append(r < t_list[i])
        mask.append(row)
    return mask


__all__ = ["__version__", "generate_staggered_drop_mask"]
