"""Post-solve validator for SST solutions."""
from __future__ import annotations

from math import radians, sin
from typing import Dict, List, Tuple

from sst_engine import ANGLE_VALUES


class SSTValidator:
    def __init__(self, grid: List[List[str]]) -> None:
        self.grid = grid
        self.num_panels = len(grid)
        self.master_len = len(grid[0]) if grid else 0

    @staticmethod
    def _to_int(value: str) -> int:
        return int(value)

    def check_symmetry(self) -> Tuple[bool, List[Tuple[int, int, int]]]:
        violations: List[Tuple[int, int, int]] = []
        for p_idx, row in enumerate(self.grid):
            for k in range(self.master_len // 2):
                mirror = self.master_len - 1 - k
                if row[k] != row[mirror]:
                    violations.append((p_idx, k, mirror))
        return len(violations) == 0, violations

    def check_continuity(self) -> Tuple[bool, List[Tuple[int, int]]]:
        violations: List[Tuple[int, int]] = []
        for p in range(1, self.num_panels):
            for k in range(self.master_len):
                if self.grid[p][k] != "-" and self.grid[p - 1][k] == "-":
                    violations.append((p, k))
        return len(violations) == 0, violations

    def check_grouping(self, limit: int) -> Tuple[bool, List[Tuple[int, int, int, str]]]:
        """Check grouping on the physical stack (drops removed)."""
        violations: List[Tuple[int, int, int, str]] = []
        for p_idx, row in enumerate(self.grid):
            effective = [v for v in row if v != "-"]
            current = None
            run_len = 0
            run_start = 0
            for idx, val in enumerate(effective):
                if val == current:
                    run_len += 1
                else:
                    current = val
                    run_len = 1
                    run_start = idx
                if run_len > limit:
                    violations.append((p_idx, run_start, run_len, current))
        return len(violations) == 0, violations

    def check_balance(self) -> List[Tuple[int, int]]:
        diffs: List[Tuple[int, int]] = []
        for p_idx, row in enumerate(self.grid):
            count_45 = sum(1 for v in row if v == "45")
            count_m45 = sum(1 for v in row if v == "-45")
            diffs.append((p_idx, count_45 - count_m45))
        return diffs

    def count_angle(self, angle_deg: int, panel_idx: int | None = None) -> int:
        """Count occurrences of angle_deg (as string) optionally limited to a panel."""
        target = str(angle_deg)
        rows = [self.grid[panel_idx]] if panel_idx is not None else self.grid
        return sum(1 for row in rows for v in row if v == target)

    def check_disorientation(self) -> Tuple[bool, List[Tuple[int, int, str, str]]]:
        """Ensure no 0/90 adjacency after drops are removed."""
        violations: List[Tuple[int, int, str, str]] = []
        for p_idx, row in enumerate(self.grid):
            effective = [v for v in row if v != "-"]
            for idx in range(len(effective) - 1):
                a, b = effective[idx], effective[idx + 1]
                if (a == "0" and b == "90") or (a == "90" and b == "0"):
                    violations.append((p_idx, idx, a, b))
        return len(violations) == 0, violations

    def check_buckling_score(self) -> Tuple[int, float]:
        """Return raw cubic-weighted buckling score and normalized fraction 0..1."""
        if not self.grid or self.master_len == 0:
            return 0, 0.0

        def cubic_weight(idx: int) -> int:
            mid = self.master_len / 2.0
            if mid == 0:
                return 0
            dist = abs(idx - mid + 0.5) / mid
            return int(1000 * (dist**3))

        ref_row = max(self.grid, key=lambda r: sum(1 for v in r if v != "-"))
        score = 0
        for k in range(self.master_len):
            if k >= len(ref_row):
                continue
            if ref_row[k] not in {"45", "-45"}:
                continue
            score += cubic_weight(k)

        max_score = sum(cubic_weight(k) for k in range(self.master_len))
        normalized = score / max_score if max_score > 0 else 0.0
        return score, normalized

    def check_drop_staggering(self, symmetry: bool = True) -> Tuple[bool, List[Tuple[int, int]]]:
        violations: List[Tuple[int, int]] = []
        if self.num_panels < 2:
            return True, violations
        for p in range(self.num_panels - 1):
            drops = [self.grid[p][k] != "-" and self.grid[p + 1][k] == "-" for k in range(self.master_len)]
            for k in range(self.master_len - 1):
                mirror = self.master_len - 1 - k
                if symmetry and k + 1 == mirror:
                    continue
                if drops[k] and drops[k + 1]:
                    violations.append((p, k))
        return len(violations) == 0, violations

    def check_widows(self, window_size: int = 3) -> Tuple[bool, List[Tuple[int, int]]]:
        """Find +45 plies that do not encounter a -45 within the look-ahead window."""
        widows: List[Tuple[int, int]] = []
        for p_idx, row in enumerate(self.grid):
            for k, val in enumerate(row):
                if val != "45":
                    continue
                found = False
                for offset in range(1, window_size + 1):
                    idx = k + offset
                    if idx < self.master_len and row[idx] == "-45":
                        found = True
                        break
                if not found:
                    widows.append((p_idx, k))
        return len(widows) == 0, widows

    def check_weighted_asymmetry(self) -> Tuple[int, List[Tuple[int, int, int, int]]]:
        """Compute moment-weighted asymmetry score using distance^2 weighting."""
        total = 0
        details: List[Tuple[int, int, int, int]] = []
        if self.master_len == 0:
            return total, details
        center = (self.master_len - 1) / 2.0
        for p_idx, row in enumerate(self.grid):
            for k in range(self.master_len // 2):
                mirror = self.master_len - 1 - k
                if row[k] == row[mirror]:
                    continue
                weight = int(round((abs(k - center)) ** 2))
                total += weight
                details.append((p_idx, k, mirror, weight))
        return total, details

    def check_target_counts(self, targets: Dict[int, Dict[int, int]]) -> Tuple[bool, List[Tuple[int, int, int, int, int]]]:
        """Return mismatches as tuples (panel, angle, target, actual, diff)."""
        mismatches: List[Tuple[int, int, int, int, int]] = []
        for p_idx, angle_targets in targets.items():
            if p_idx >= self.num_panels:
                mismatches.append((p_idx, -999, 0, 0, 0))
                continue
            row = self.grid[p_idx]
            counts: Dict[int, int] = {deg: 0 for deg in ANGLE_VALUES}
            for v in row:
                if v == "-":
                    continue
                deg = int(v)
                counts[deg] = counts.get(deg, 0) + 1
            for angle_deg, target in angle_targets.items():
                actual = counts.get(angle_deg, 0)
                if actual != target:
                    mismatches.append((p_idx, angle_deg, target, actual, actual - target))
        return len(mismatches) == 0, mismatches

    def check_surface_block(self, size: int) -> Tuple[bool, List[Tuple[int, int]]]:
        """Ensure the top/bottom surface block plies are never dropped."""
        if size <= 0 or self.master_len == 0:
            return True, []
        size = min(size, self.master_len)
        indices = list(range(size)) + list(range(max(0, self.master_len - size), self.master_len))
        seen: set[int] = set()
        ordered_indices: List[int] = []
        for idx in indices:
            if idx in seen:
                continue
            seen.add(idx)
            ordered_indices.append(idx)

        violations: List[Tuple[int, int]] = []
        for p_idx, row in enumerate(self.grid):
            for idx in ordered_indices:
                if row[idx] == "-":
                    violations.append((p_idx, idx))
        return len(violations) == 0, violations

    def check_drop_balance(
        self, tolerance: float = 1e-6
    ) -> Tuple[bool, List[float], List[List[Tuple[int, int, int, float]]]]:
        """Compute dipole imbalance moments for drops across each panel transition."""
        if self.num_panels < 2 or self.master_len == 0:
            return True, [], []

        moments: List[float] = []
        details: List[List[Tuple[int, int, int, float]]] = []

        for t_idx in range(self.num_panels - 1):
            moment = 0.0
            t_details: List[Tuple[int, int, int, float]] = []
            for k in range(self.master_len):
                top_val = self.grid[t_idx][k]
                bottom_val = self.grid[t_idx + 1][k]
                if top_val == "-" or bottom_val != "-":
                    continue
                try:
                    angle = int(top_val)
                except ValueError:
                    continue
                if angle not in (45, -45, 0, 90):
                    continue
                dist2 = 2 * k - (self.master_len - 1)
                contribution = sin(radians(angle)) * dist2
                # Only +/-45 contribute; others add zero.
                if abs(angle) == 45:
                    moment += contribution
                    t_details.append((t_idx, k, angle, contribution))
            moments.append(moment)
            details.append(t_details)

        ok = all(abs(m) <= tolerance for m in moments) if moments else True
        return ok, moments, details
