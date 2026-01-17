from __future__ import annotations

from typing import Optional, Set


def surface_plies_ok(
    grid,
    *,
    n_surface: int = 2,
    both_surfaces: bool = True,
    require_no_drop: bool = True,
    allowed: Optional[Set[str]] = None,
) -> bool:
    if not grid:
        return True
    if n_surface <= 0:
        return True
    allowed = allowed or {"+45", "-45"}
    R = len(grid)
    P = len(grid[0])
    for p in range(P):
        active_rows = [r for r in range(R) if grid[r][p] != "DROP"]
        if require_no_drop and len(active_rows) < n_surface:
            return False
        if both_surfaces and require_no_drop and len(active_rows) < 2 * n_surface:
            return False
        top_rows = active_rows[:n_surface]
        for r in top_rows:
            if grid[r][p] not in allowed:
                return False
        if both_surfaces:
            bottom_rows = active_rows[-n_surface:]
            for r in bottom_rows:
                if grid[r][p] not in allowed:
                    return False
    return True


def disorientation_ok(grid, max_delta: int = 45) -> bool:
    if not grid:
        return True
    angle_deg = {"0": 0.0, "90": 90.0, "+45": 45.0, "-45": -45.0}
    R = len(grid)
    P = len(grid[0])
    for p in range(P):
        active = [grid[r][p] for r in range(R) if grid[r][p] != "DROP"]
        for a, b in zip(active, active[1:]):
            da = angle_deg.get(a)
            db = angle_deg.get(b)
            if da is None or db is None:
                continue
            diff = abs(da - db)
            diff = min(diff, abs(diff - 180.0), abs(diff + 180.0))
            if diff > max_delta + 1e-9:
                return False
    return True


__all__ = ["surface_plies_ok", "disorientation_ok"]
