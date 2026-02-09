from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple


ANGLE_STRINGS = ["0", "90", "+45", "-45"]
ANGLE_SET = set(ANGLE_STRINGS)


@dataclass
class ScoreMetrics:
    inband_0_90: int
    total_0_90: int
    external_violations: int
    external_preference_miss: int
    drop_event_excess: int
    drop_event_windows_exceed: int
    coupling_good: int
    coupling_bad: int
    coupling_good_inband: int
    coupling_bad_inband: int
    same_angle_adj_total: int
    same_angle_adj_inband: int
    same_angle_adj_penalty: int
    max_run_lengths: List[int]
    orientation_violations: List[str]
    reg_penalty: int
    adjacency_pairs_total: List[Tuple[int, int, int, str, str, bool]]
    adjacency_pairs_inband: List[Tuple[int, int, int, str, str, bool]]


def _active_rows(grid: List[List[str]], panel: int) -> List[int]:
    return [r for r, row in enumerate(grid) if row[panel] != "DROP"]


def _adjacent_pairs(grid: List[List[str]], panel: int) -> List[Tuple[int, int]]:
    active_rows = _active_rows(grid, panel)
    return list(zip(active_rows, active_rows[1:]))


def _in_band(idx: int, band_k: Optional[int], R: int) -> bool:
    if band_k is None:
        return True
    return idx < band_k or idx >= R - band_k


def orientation_percentage_violations(
    grid: List[List[str]],
    T: List[int],
    min_pct: Optional[float],
    max_pct: Optional[float],
    special_max_pct: Optional[Dict[str, float]] = None,
) -> List[str]:
    def pct_to_fraction(value: Optional[float]) -> Optional[float]:
        if value is None:
            return None
        value = float(value)
        if value > 1.0:
            return value / 100.0
        return value

    def normalize_group_key(value: object) -> str:
        if value is None:
            raise ValueError("special_max_pct keys must not be null")
        if isinstance(value, bool):
            raise ValueError("special_max_pct keys must not be bool")
        if isinstance(value, (int, float)):
            raw = int(value)
            if raw in (0, 90, 45, -45):
                if raw == 0:
                    return "0"
                if raw == 90:
                    return "90"
                return "+/-45"
            if raw in (0, 1, 2, 3):
                if raw == 0:
                    return "0"
                if raw == 1:
                    return "90"
                return "+/-45"
            raise ValueError(f"Unknown special_max_pct key: {value}")
        text = str(value).strip().upper()
        if text in ("0", "0°"):
            return "0"
        if text in ("90", "90°"):
            return "90"
        if text in (
            "+/-45",
            "+/-45°",
            "±45",
            "±45°",
            "+45/-45",
            "-45/+45",
            "45+(-45)",
            "(45+(-45))",
            "PM45",
            "+45",
            "-45",
            "45",
            "+45°",
            "-45°",
            "45°",
        ):
            return "+/-45"
        raise ValueError(f"Unknown special_max_pct key: {value}")

    violations: List[str] = []
    min_pct = pct_to_fraction(min_pct)
    max_pct = pct_to_fraction(max_pct)
    special_max_pct = special_max_pct or {}
    special_max_group: Dict[str, float] = {}
    for key, value in special_max_pct.items():
        group = normalize_group_key(key)
        pct = pct_to_fraction(value)
        if pct is None:
            continue
        prev = special_max_group.get(group)
        if prev is None or pct < prev:
            special_max_group[group] = pct
    P = len(T)
    R = len(grid)
    for p in range(P):
        counts = {a: 0 for a in ANGLE_STRINGS}
        for r in range(R):
            val = grid[r][p]
            if val in counts:
                counts[val] += 1
        group_counts = {
            "0": counts["0"],
            "+/-45": counts["+45"] + counts["-45"],
            "90": counts["90"],
        }
        for group, count in group_counts.items():
            t = T[p]
            if min_pct is not None:
                if count < int((min_pct * t) + 0.999999):
                    violations.append(f"panel {p} group {group} below min: {count}")
            max_pct_group = special_max_group.get(group, max_pct)
            if max_pct_group is not None:
                if count > int((max_pct_group * t) + 1e-9):
                    violations.append(f"panel {p} group {group} above max: {count}")
    return violations


def score_sst(
    grid: List[List[str]],
    T: Optional[List[int]] = None,
    band_k: Optional[int] = None,
    drop_window: int = 3,
    drop_k: int = 1,
    min_pct: Optional[float] = None,
    max_pct: Optional[float] = None,
    special_max_pct: Optional[Dict[str, float]] = None,
    reg_weight: int = 1,
    reg_cluster_window: int = 3,
    reg_cluster_k: int = 2,
    reg_cluster_weight: int = 1,
    same_angle_weight: Optional[int] = None,
    same_angle_w2: Optional[int] = None,
    same_angle_w3: Optional[int] = None,
    same_angle_w4: Optional[int] = None,
) -> ScoreMetrics:
    if not grid:
        raise ValueError("grid is empty")
    R = len(grid)
    P = len(grid[0])
    total_0_90 = 0
    inband_0_90 = 0
    coupling_good = 0
    coupling_bad = 0
    coupling_good_inband = 0
    coupling_bad_inband = 0
    same_angle_adj_total = 0
    same_angle_adj_inband = 0
    max_runs: List[int] = []
    adjacency_pairs_total: List[Tuple[int, int, int, str, str, bool]] = []
    adjacency_pairs_inband: List[Tuple[int, int, int, str, str, bool]] = []

    w2 = 1 if same_angle_w2 is None else int(same_angle_w2)
    w3 = 3 if same_angle_w3 is None else int(same_angle_w3)
    w4 = 5 if same_angle_w4 is None else int(same_angle_w4)

    def _same_angle_weight(run_len: int) -> int:
        if run_len == 2:
            return w2
        if run_len == 3:
            return w3
        if run_len == 4:
            return w4
        if run_len >= 5:
            return 2 * run_len - 3
        return 0

    for p in range(P):
        pairs = _adjacent_pairs(grid, p)
        run = 1
        best_run = 1
        prev_angle = None
        prev_row = None
        active_rows = _active_rows(grid, p)
        for idx, r in enumerate(active_rows):
            angle = grid[r][p]
            if idx == 0:
                prev_angle = angle
                prev_row = r
                continue
            if angle == prev_angle:
                run += 1
                penalty = _same_angle_weight(run)
                same_angle_adj_total += penalty
                if _in_band(prev_row, band_k, R) and _in_band(r, band_k, R):
                    same_angle_adj_inband += penalty
            else:
                run = 1
            prev_angle = angle
            prev_row = r
            best_run = max(best_run, run)
        if not active_rows:
            best_run = 0
        max_runs.append(best_run)
        for r, k in pairs:
            a = grid[r][p]
            b = grid[k][p]
            in_band = _in_band(r, band_k, R) and _in_band(k, band_k, R)
            adjacency_pairs_total.append((p, r, k, a, b, in_band))
            if in_band:
                adjacency_pairs_inband.append((p, r, k, a, b, True))
            if {a, b} == {"0", "90"}:
                total_0_90 += 1
                if in_band:
                    inband_0_90 += 1
        for idx, r in enumerate(active_rows):
            angle = grid[r][p]
            if angle not in ("+45", "-45"):
                continue
            opposite = "-45" if angle == "+45" else "+45"
            prev_angle = (
                grid[active_rows[idx - 1]][p] if idx > 0 else None
            )
            next_angle = (
                grid[active_rows[idx + 1]][p]
                if idx + 1 < len(active_rows)
                else None
            )
            paired = (prev_angle == opposite) or (next_angle == opposite)
            if paired:
                coupling_good += 1
            else:
                coupling_bad += 1
            if band_k is None:
                if paired:
                    coupling_good_inband += 1
                else:
                    coupling_bad_inband += 1
                continue
            if not _in_band(r, band_k, R):
                continue
            prev_inband = (
                idx > 0 and _in_band(active_rows[idx - 1], band_k, R)
            )
            next_inband = (
                idx + 1 < len(active_rows)
                and _in_band(active_rows[idx + 1], band_k, R)
            )
            if not (prev_inband or next_inband):
                continue
            paired_inband = (
                (prev_inband and prev_angle == opposite)
                or (next_inband and next_angle == opposite)
            )
            if paired_inband:
                coupling_good_inband += 1
            else:
                coupling_bad_inband += 1
    external_violations = 0
    external_preference_miss = 0
    for p in range(P):
        active_rows = _active_rows(grid, p)
        if len(active_rows) < 2:
            external_violations += 1
            continue
        a = grid[active_rows[0]][p]
        b = grid[active_rows[1]][p]
        a_pm = a in ("+45", "-45")
        b_pm = b in ("+45", "-45")
        if not a_pm:
            external_violations += 1
        if not b_pm:
            external_violations += 1
        if a_pm and b_pm:
            order_key = None
            if a == "+45" and b == "-45":
                order_key = "+45/-45"
            elif a == "-45" and b == "+45":
                order_key = "-45/+45"
            if order_key not in {"+45/-45", "-45/+45"}:
                external_preference_miss += 1
                external_violations += 1

    drop_event_excess = 0
    drop_event_windows_exceed = 0
    for p in range(P - 1):
        drop_events = [
            1 if grid[r][p] != "DROP" and grid[r][p + 1] == "DROP" else 0
            for r in range(R)
        ]
        for start in range(0, R - drop_window + 1):
            count = sum(drop_events[start : start + drop_window])
            excess = max(0, count - drop_k)
            drop_event_excess += excess
            if count > drop_k:
                drop_event_windows_exceed += 1

    orientation_violations: List[str] = []
    if T is not None:
        orientation_violations = orientation_percentage_violations(
            grid,
            T,
            min_pct,
            max_pct,
            special_max_pct,
        )

    reg_penalty = 0
    if T is not None:
        for p in range(P):
            t = T[p]
            counts = {a: 0 for a in ANGLE_STRINGS}
            for r in range(R):
                val = grid[r][p]
                if val in counts:
                    counts[val] += 1
            for angle in ANGLE_STRINGS:
                count_theta = counts[angle]
                cum = 0
                pos = 0
                for r in range(R):
                    val = grid[r][p]
                    if val == "DROP":
                        continue
                    pos += 1
                    if val == angle:
                        cum += 1
                    diff = abs(cum * t - pos * count_theta)
                    reg_penalty += diff
        if reg_cluster_window > 1 and reg_cluster_window <= R:
            for p in range(P):
                for angle in ANGLE_STRINGS:
                    for start in range(0, R - reg_cluster_window + 1):
                        count = 0
                        for r in range(start, start + reg_cluster_window):
                            if grid[r][p] == angle:
                                count += 1
                        excess = max(0, count - reg_cluster_k)
                        reg_penalty += excess * int(reg_cluster_weight)
        reg_penalty *= int(reg_weight)

    same_angle_adj_penalty = 0
    if same_angle_weight is not None:
        count = same_angle_adj_inband if band_k is not None else same_angle_adj_total
        same_angle_adj_penalty = int(same_angle_weight) * count

    return ScoreMetrics(
        inband_0_90=inband_0_90,
        total_0_90=total_0_90,
        external_violations=external_violations,
        external_preference_miss=external_preference_miss,
        drop_event_excess=drop_event_excess,
        drop_event_windows_exceed=drop_event_windows_exceed,
        coupling_good=coupling_good,
        coupling_bad=coupling_bad,
        coupling_good_inband=coupling_good_inband,
        coupling_bad_inband=coupling_bad_inband,
        same_angle_adj_total=same_angle_adj_total,
        same_angle_adj_inband=same_angle_adj_inband,
        same_angle_adj_penalty=same_angle_adj_penalty,
        max_run_lengths=max_runs,
        orientation_violations=orientation_violations,
        reg_penalty=reg_penalty,
        adjacency_pairs_total=adjacency_pairs_total,
        adjacency_pairs_inband=adjacency_pairs_inband,
    )
