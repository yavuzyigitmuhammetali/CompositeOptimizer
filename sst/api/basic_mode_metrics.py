from __future__ import annotations

from typing import Any, Dict, List, Optional

from sst.rules.dropoff_strategy import DEFAULT_STRATEGY_ID
from sst.scoring.dropoff import drop_quality_metrics


_ANGLE_KEYS = ("0", "90", "+45", "-45")
_DROP_OFF_METRIC_DEFAULT_PARAMS = {
    "surface_guard_rows": 2,
    "valley_count_weight": 1,
    "valley_depth_weight": 1,
    "angle_valley_count_weight": 1,
    "angle_valley_depth_weight": 1,
    "cross_boundary_weight": 1,
    "same_angle_order_window": 3,
}


def _counts_per_panel(grid: List[List[str]]) -> List[Dict[str, int]]:
    if not grid:
        return []
    P = len(grid[0])
    counts = [{angle: 0 for angle in _ANGLE_KEYS} for _ in range(P)]
    for row in grid:
        for p, val in enumerate(row):
            if val in counts[p]:
                counts[p][val] += 1
    return counts


def _drop_monotonic(grid: List[List[str]]) -> bool:
    if not grid:
        return True
    R = len(grid)
    P = len(grid[0])
    for r in range(R):
        dropped = False
        for p in range(P):
            if grid[r][p] == "DROP":
                dropped = True
            elif dropped:
                return False
    return True


def _is_symmetric(grid: List[List[str]]) -> bool:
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


def _is_balanced(grid: List[List[str]]) -> bool:
    for counts in _counts_per_panel(grid):
        if counts["+45"] != counts["-45"]:
            return False
    return True


def _max_contiguity(grid: List[List[str]]) -> int:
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


def _extract_metrics(
    grid: List[List[str]], drop_off_cfg: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    metrics = {
        "panel_counts": _counts_per_panel(grid),
        "drop_monotonic": _drop_monotonic(grid),
        "symmetric": _is_symmetric(grid),
        "balanced": _is_balanced(grid),
        "max_contiguity": _max_contiguity(grid),
    }
    params = dict((drop_off_cfg or {}).get("params", {}))
    surface_guard_rows = params.get(
        "surface_guard_rows", _DROP_OFF_METRIC_DEFAULT_PARAMS["surface_guard_rows"]
    )
    drop_quality = drop_quality_metrics(
        grid,
        surface_guard_rows=int(surface_guard_rows),
        same_angle_order_window=int(
            params.get(
                "same_angle_order_window",
                _DROP_OFF_METRIC_DEFAULT_PARAMS["same_angle_order_window"],
            )
        ),
    )
    drop_quality["enabled"] = (drop_off_cfg or {}).get("enabled", True)
    drop_quality["strategy_id"] = (drop_off_cfg or {}).get(
        "strategy_id", DEFAULT_STRATEGY_ID.value
    )
    drop_quality["strategy_id_raw"] = (drop_off_cfg or {}).get("strategy_id_raw")
    drop_quality["params"] = {
        "surface_guard_rows": int(surface_guard_rows),
        "valley_count_weight": int(
            params.get(
                "valley_count_weight",
                _DROP_OFF_METRIC_DEFAULT_PARAMS["valley_count_weight"],
            )
        ),
        "valley_depth_weight": int(
            params.get(
                "valley_depth_weight",
                _DROP_OFF_METRIC_DEFAULT_PARAMS["valley_depth_weight"],
            )
        ),
        "angle_valley_count_weight": int(
            params.get(
                "angle_valley_count_weight",
                _DROP_OFF_METRIC_DEFAULT_PARAMS["angle_valley_count_weight"],
            )
        ),
        "angle_valley_depth_weight": int(
            params.get(
                "angle_valley_depth_weight",
                _DROP_OFF_METRIC_DEFAULT_PARAMS["angle_valley_depth_weight"],
            )
        ),
        "cross_boundary_weight": int(
            params.get(
                "cross_boundary_weight",
                _DROP_OFF_METRIC_DEFAULT_PARAMS["cross_boundary_weight"],
            )
        ),
        "same_angle_order_window": int(
            params.get(
                "same_angle_order_window",
                _DROP_OFF_METRIC_DEFAULT_PARAMS["same_angle_order_window"],
            )
        ),
    }
    metrics["drop_quality"] = drop_quality
    totals = drop_quality.get("totals", {})
    metrics["drop_adjacent_pairs"] = totals.get("adjacent_drop_pairs", 0)
    metrics["drop_max_consecutive"] = totals.get("max_consecutive", 0)
    metrics["drop_surface_count"] = totals.get("surface_drop_count", 0)
    metrics["drop_valley_count"] = totals.get("valley_count", 0)
    metrics["drop_valley_depth_total"] = totals.get("valley_depth_total", 0)
    angle_valleys = (totals.get("angle_valleys") or {}).get("totals", {})
    metrics["drop_angle_valley_count"] = angle_valleys.get("valley_count", 0)
    metrics["drop_angle_valley_depth_total"] = angle_valleys.get(
        "valley_depth_total", 0
    )
    return metrics


__all__ = [
    "_counts_per_panel",
    "_drop_monotonic",
    "_extract_metrics",
    "_is_balanced",
    "_is_symmetric",
    "_max_contiguity",
]
