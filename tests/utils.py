from __future__ import annotations

from typing import Dict, List

ANGLE_STRINGS = ["0", "90", "+45", "-45"]


def counts_per_panel(grid: List[List[str]]) -> List[Dict[str, int]]:
    if not grid:
        return []
    P = len(grid[0])
    counts = [{angle: 0 for angle in ANGLE_STRINGS} for _ in range(P)]
    for row in grid:
        for p, val in enumerate(row):
            if val in counts[p]:
                counts[p][val] += 1
    return counts


def is_symmetric(grid: List[List[str]]) -> bool:
    if not grid:
        return True
    R = len(grid)
    P = len(grid[0])
    for r in range(R):
        mirror = R - 1 - r
        for p in range(P):
            if grid[r][p] != grid[mirror][p]:
                return False
    return True


def is_balanced(grid: List[List[str]]) -> bool:
    for counts in counts_per_panel(grid):
        if counts["+45"] != counts["-45"]:
            return False
    return True


def max_contiguity(grid: List[List[str]]) -> int:
    if not grid:
        return 0
    R = len(grid)
    P = len(grid[0])
    max_run = 0
    for p in range(P):
        run = 0
        prev = None
        for r in range(R):
            val = grid[r][p]
            if val == "DROP":
                run = 0
                prev = None
                continue
            if val == prev:
                run += 1
            else:
                run = 1
                prev = val
            if run > max_run:
                max_run = run
    return max_run


def external_plies_ok(grid: List[List[str]]) -> bool:
    if not grid:
        return True
    R = len(grid)
    P = len(grid[0])
    for p in range(P):
        surface = None
        for r in range(R):
            if grid[r][p] != "DROP":
                surface = grid[r][p]
                break
        if surface not in ("+45", "-45"):
            return False
    return True


def drop_monotonic(grid: List[List[str]]) -> bool:
    if not grid:
        return True
    R = len(grid)
    P = len(grid[0])
    for r in range(R):
        dropped = False
        for p in range(P):
            val = grid[r][p]
            if val == "DROP":
                dropped = True
            elif dropped:
                return False
    return True
