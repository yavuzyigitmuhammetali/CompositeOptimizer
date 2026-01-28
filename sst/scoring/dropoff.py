from __future__ import annotations

from typing import Dict, List, Tuple


DROP_VALUE = "DROP"


def _bin_ranges(length: int, bins: int) -> List[Tuple[int, int]]:
    if bins <= 0 or length <= 0:
        return []
    base = length // bins
    extra = length % bins
    ranges: List[Tuple[int, int]] = []
    start = 0
    for idx in range(bins):
        size = base + (1 if idx < extra else 0)
        end = start + size
        if size <= 0:
            break
        ranges.append((start, end))
        start = end
    return ranges


def _rounded_div(numer: int, denom: int) -> int:
    if denom <= 0:
        return 0
    return (numer + denom // 2) // denom


def drop_events_from_grid(grid: List[List[str]]) -> List[List[int]]:
    if not grid:
        return []
    R = len(grid)
    P = len(grid[0])
    drops_by_boundary: List[List[int]] = []
    for b in range(P - 1):
        drops = [0] * R
        for r in range(R):
            if grid[r][b] != DROP_VALUE and grid[r][b + 1] == DROP_VALUE:
                drops[r] = 1
        drops_by_boundary.append(drops)
    return drops_by_boundary


def drop_quality_metrics(
    grid: List[List[str]],
    *,
    bin_count: int = 4,
    cover_count: int = 2,
    stagger_delta: int = 1,
) -> Dict[str, object]:
    if not grid:
        return {
            "per_boundary": [],
            "totals": {
                "total_drops": 0,
                "adjacent_drop_pairs": 0,
                "max_consecutive": 0,
                "surface_drop_count": 0,
                "bin_deviation_sum": 0,
                "cumulative_deviation_sum": 0,
                "cross_boundary_overlap": 0,
            },
        }
    R = len(grid)
    drops_by_boundary = drop_events_from_grid(grid)
    max_bins = min(8, max(1, R))
    bins = max(2, min(int(bin_count), max_bins)) if R >= 2 else max_bins
    if bins < 2:
        bins = max_bins
    ranges = _bin_ranges(R, bins) if bins >= 2 else [(0, R)]
    max_cover = max(0, R // 4)
    cover = max(0, min(int(cover_count), max_cover))
    surface_indices = list(range(cover)) + list(range(R - cover, R)) if cover > 0 else []
    delta = max(0, min(int(stagger_delta), 2))

    per_boundary: List[Dict[str, int]] = []
    total_adj = 0
    total_surface = 0
    total_midplane = 0
    total_bin_dev = 0
    total_cum_dev = 0
    total_drops_sum = 0
    max_consecutive = 0

    for b, drops in enumerate(drops_by_boundary):
        total_drops = sum(drops)
        total_drops_sum += total_drops

        adj_pairs = 0
        run = 0
        max_run = 0
        for k in range(R - 1):
            if drops[k] and drops[k + 1]:
                adj_pairs += 1
        for k in range(R):
            if drops[k]:
                run += 1
                if run > max_run:
                    max_run = run
            else:
                run = 0

        surface_count = sum(drops[k] for k in surface_indices) if surface_indices else 0

        midplane_violations = 0
        for k in range(R // 2):
            mirror = R - 1 - k
            if drops[k] != drops[mirror]:
                midplane_violations += 1

        bin_dev = 0
        for start, end in ranges:
            size = end - start
            if size <= 0:
                continue
            bin_count_actual = sum(drops[start:end])
            target = _rounded_div(total_drops * size, R)
            bin_dev += abs(bin_count_actual - target)

        cum_dev = 0
        if total_drops > 0:
            cumulative = 0
            for k in range(R):
                cumulative += drops[k]
                ideal_scaled = (k + 1) * total_drops
                actual_scaled = cumulative * R
                cum_dev += abs(actual_scaled - ideal_scaled)

        per_boundary.append(
            {
                "boundary": b,
                "total_drops": total_drops,
                "adjacent_drop_pairs": adj_pairs,
                "max_consecutive": max_run,
                "surface_drop_count": surface_count,
                "midplane_symmetry_violations": midplane_violations,
                "bin_deviation_sum": bin_dev,
                "cumulative_deviation_sum": cum_dev,
            }
        )

        total_adj += adj_pairs
        total_surface += surface_count
        total_midplane += midplane_violations
        total_bin_dev += bin_dev
        total_cum_dev += cum_dev
        if max_run > max_consecutive:
            max_consecutive = max_run

    cross_overlap = 0
    if delta >= 0 and len(drops_by_boundary) >= 2:
        for b in range(len(drops_by_boundary) - 1):
            left = drops_by_boundary[b]
            right = drops_by_boundary[b + 1]
            for k in range(R):
                if not left[k]:
                    continue
                for offset in range(-delta, delta + 1):
                    k2 = k + offset
                    if 0 <= k2 < R and right[k2]:
                        cross_overlap += 1

    return {
        "per_boundary": per_boundary,
        "totals": {
            "total_drops": total_drops_sum,
            "adjacent_drop_pairs": total_adj,
            "max_consecutive": max_consecutive,
            "surface_drop_count": total_surface,
            "midplane_symmetry_violations": total_midplane,
            "bin_deviation_sum": total_bin_dev,
            "cumulative_deviation_sum": total_cum_dev,
            "cross_boundary_overlap": cross_overlap,
        },
    }


__all__ = ["drop_events_from_grid", "drop_quality_metrics"]
