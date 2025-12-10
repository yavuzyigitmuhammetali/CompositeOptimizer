"""Post-solve validator for SST solutions."""
from __future__ import annotations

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
