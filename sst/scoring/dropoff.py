from __future__ import annotations

from typing import Dict, List


DROP_VALUE = "DROP"
_ANGLES = ("0", "90", "+45", "-45")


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
    surface_guard_rows: int = 2,
    same_angle_order_window: int = 3,
) -> Dict[str, object]:
    if not grid:
        return {
            "per_boundary": [],
            "totals": {
                "total_drops": 0,
                "adjacent_drop_pairs": 0,
                "max_consecutive": 0,
                "surface_drop_count": 0,
                "valley_count": 0,
                "valley_depth_total": 0,
                "angle_valleys": {
                    "per_angle": {
                        angle: {"valley_count": 0, "valley_depth_total": 0}
                        for angle in _ANGLES
                    },
                    "totals": {"valley_count": 0, "valley_depth_total": 0},
                },
                "same_angle_order_conflicts": 0,
                "alternation_conflicts": 0,
                "cross_boundary_same_angle": 0,
            },
        }

    R = len(grid)
    drops_by_boundary = drop_events_from_grid(grid)
    max_surface = max(0, R // 4)
    s = max(0, min(int(surface_guard_rows), max_surface))
    surface_indices = list(range(s)) + list(range(R - s, R)) if s > 0 else []

    per_boundary: List[Dict[str, object]] = []
    total_drops_sum = 0
    total_adj = 0
    total_surface = 0
    max_consecutive = 0

    totals_by_b: List[int] = [0] * len(drops_by_boundary)
    sum_idx_by_b: List[int] = [0] * len(drops_by_boundary)
    avg_depth_by_b: List[float] = [0.0] * len(drops_by_boundary)

    totals_by_b_angle: List[Dict[str, int]] = [
        {angle: 0 for angle in _ANGLES} for _ in range(len(drops_by_boundary))
    ]
    sum_idx_by_b_angle: List[Dict[str, int]] = [
        {angle: 0 for angle in _ANGLES} for _ in range(len(drops_by_boundary))
    ]

    for b, drops in enumerate(drops_by_boundary):
        td = sum(drops)
        totals_by_b[b] = td
        total_drops_sum += td

        sum_idx = 0
        adj_pairs = 0
        run = 0
        max_run = 0
        for r in range(R):
            if drops[r]:
                sum_idx += r
                run += 1
                if run > max_run:
                    max_run = run
            else:
                run = 0
            if r < R - 1 and drops[r] and drops[r + 1]:
                adj_pairs += 1

        sum_idx_by_b[b] = sum_idx
        avg_depth = (sum_idx / td) if td > 0 else 0.0
        avg_depth_by_b[b] = float(avg_depth)

        surface_count = sum(drops[r] for r in surface_indices) if surface_indices else 0

        per_boundary.append(
            {
                "boundary": b,
                "total_drops": td,
                "sum_idx": sum_idx,
                "avg_depth": avg_depth if td > 0 else None,
                "adjacent_drop_pairs": adj_pairs,
                "max_consecutive": max_run,
                "surface_drop_count": surface_count,
            }
        )

        total_adj += adj_pairs
        total_surface += surface_count
        if max_run > max_consecutive:
            max_consecutive = max_run

        # Per-angle drop summaries for angle-aware metrics.
        for r in range(R):
            if not drops[r]:
                continue
            angle = grid[r][b]
            if angle in totals_by_b_angle[b]:
                totals_by_b_angle[b][angle] += 1
                sum_idx_by_b_angle[b][angle] += r

    # SAWTOOTH valley metrics (match solver logic; cross-multiplied, no division).
    valley_count = 0
    valley_depth_total = 0
    B = len(drops_by_boundary)
    for b in range(1, B - 1):
        td_prev = totals_by_b[b - 1]
        td_cur = totals_by_b[b]
        td_next = totals_by_b[b + 1]
        if td_prev == 0 or td_cur == 0 or td_next == 0:
            continue
        sum_prev = sum_idx_by_b[b - 1]
        sum_cur = sum_idx_by_b[b]
        sum_next = sum_idx_by_b[b + 1]
        # Strict mean comparisons implemented as "+1 <= ..." in the solver.
        left_ok = (sum_cur * td_prev + 1) <= (sum_prev * td_cur)
        right_ok = (sum_cur * td_next + 1) <= (sum_next * td_cur)
        if not (left_ok and right_ok):
            continue
        valley_count += 1
        left_depth = (sum_prev * td_cur) - (sum_cur * td_prev)
        right_depth = (sum_next * td_cur) - (sum_cur * td_next)
        # Depth is non-negative for true valleys; keep it robust anyway.
        valley_depth_total += max(0, int(left_depth)) + max(0, int(right_depth))

    # Angle-aware valley metrics: same SAWTOOTH metric but computed independently per angle.
    angle_per: Dict[str, Dict[str, int]] = {}
    angle_valley_count_total = 0
    angle_valley_depth_total = 0
    for angle in _ANGLES:
        a_count = 0
        a_depth = 0
        for b in range(1, B - 1):
            td_prev = totals_by_b_angle[b - 1][angle]
            td_cur = totals_by_b_angle[b][angle]
            td_next = totals_by_b_angle[b + 1][angle]
            if td_prev == 0 or td_cur == 0 or td_next == 0:
                continue
            sum_prev = sum_idx_by_b_angle[b - 1][angle]
            sum_cur = sum_idx_by_b_angle[b][angle]
            sum_next = sum_idx_by_b_angle[b + 1][angle]
            left_ok = (sum_cur * td_prev + 1) <= (sum_prev * td_cur)
            right_ok = (sum_cur * td_next + 1) <= (sum_next * td_cur)
            if not (left_ok and right_ok):
                continue
            a_count += 1
            left_depth = (sum_prev * td_cur) - (sum_cur * td_prev)
            right_depth = (sum_next * td_cur) - (sum_cur * td_next)
            a_depth += max(0, int(left_depth)) + max(0, int(right_depth))
        angle_per[angle] = {"valley_count": a_count, "valley_depth_total": a_depth}
        angle_valley_count_total += a_count
        angle_valley_depth_total += a_depth

    # Cross-boundary same-angle adjacent-row drops (matches SAWTOOTH_CROSS solver logic).
    cross_boundary_same_angle = 0
    for b in range(B - 1):
        for r in range(R - 1):
            # Forward diagonal: row r@b and row (r+1)@(b+1), same angle.
            if drops_by_boundary[b][r] and drops_by_boundary[b + 1][r + 1]:
                a_r = grid[r][b]
                a_r1 = grid[r + 1][b + 1]
                if a_r == a_r1 and a_r != DROP_VALUE:
                    cross_boundary_same_angle += 1
            # Backward diagonal: row (r+1)@b and row r@(b+1), same angle.
            if drops_by_boundary[b][r + 1] and drops_by_boundary[b + 1][r]:
                a_r1b = grid[r + 1][b]
                a_rb1 = grid[r][b + 1]
                if a_r1b == a_rb1 and a_r1b != DROP_VALUE:
                    cross_boundary_same_angle += 1

    drop_pos_by_row: List[int] = []
    for r in range(R):
        pos = B
        for b in range(B):
            if drops_by_boundary[b][r]:
                pos = b
                break
        drop_pos_by_row.append(pos)

    same_angle_order_window = max(3, int(same_angle_order_window))
    same_angle_order_conflicts = 0
    for r in range(R - same_angle_order_window + 1):
        angle_window = [
            grid[r + offset][0] for offset in range(same_angle_order_window)
        ]
        angle0 = angle_window[0]
        if angle0 == DROP_VALUE or any(angle != angle0 for angle in angle_window[1:]):
            continue
        pos_window = [
            drop_pos_by_row[r + offset] for offset in range(same_angle_order_window)
        ]
        monotone_desc = all(
            pos_window[idx] > pos_window[idx + 1]
            for idx in range(same_angle_order_window - 1)
        )
        monotone_asc = all(
            pos_window[idx] < pos_window[idx + 1]
            for idx in range(same_angle_order_window - 1)
        )
        if monotone_desc or monotone_asc:
            same_angle_order_conflicts += 1

    return {
        "per_boundary": per_boundary,
        "totals": {
            "total_drops": total_drops_sum,
            "adjacent_drop_pairs": total_adj,
            "max_consecutive": max_consecutive,
            "surface_drop_count": total_surface,
            "valley_count": valley_count,
            "valley_depth_total": valley_depth_total,
            "angle_valleys": {
                "per_angle": angle_per,
                "totals": {
                    "valley_count": angle_valley_count_total,
                    "valley_depth_total": angle_valley_depth_total,
                },
            },
            "same_angle_order_conflicts": same_angle_order_conflicts,
            "alternation_conflicts": cross_boundary_same_angle,
            "cross_boundary_same_angle": cross_boundary_same_angle,
        },
    }


__all__ = ["drop_events_from_grid", "drop_quality_metrics"]
