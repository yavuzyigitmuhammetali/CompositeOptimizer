"""
Multi-panel blending algorithms.

Ensures consistency and manufacturability across panel transitions.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, TYPE_CHECKING

from ..constants import Angle

if TYPE_CHECKING:
    from ..models.laminate import Laminate
    from ..models.panel import PanelSet
    from ..models.sst import SST


class BlendingError(Exception):
    """Error in blending operation."""

    pass


@dataclass
class BlendingIssue:
    """Describes a blending issue between panels."""

    issue_type: str
    ply_index: int
    from_panel: int
    to_panel: int
    message: str
    severity: str = "error"  # error, warning

    def __str__(self) -> str:
        return f"[{self.severity.upper()}] Ply {self.ply_index}, P{self.from_panel}→P{self.to_panel}: {self.message}"


@dataclass
class BlendingResult:
    """Result of blending validation."""

    is_valid: bool
    issues: List[BlendingIssue] = field(default_factory=list)

    @property
    def error_count(self) -> int:
        """Count errors."""
        return sum(1 for i in self.issues if i.severity == "error")

    @property
    def warning_count(self) -> int:
        """Count warnings."""
        return sum(1 for i in self.issues if i.severity == "warning")


class BlendingValidator:
    """
    Validates blending constraints across panels.
    
    Key rules:
    1. Ply angles cannot change between panels (only drop allowed)
    2. Once dropped, ply cannot reappear
    3. All plies in thin panel must exist in thicker panels
    """

    def validate_sst(self, sst: "SST") -> BlendingResult:
        """Validate complete SST for blending issues."""
        issues: List[BlendingIssue] = []

        for ply_idx in range(sst.rows):
            issues.extend(self._validate_ply_row(sst, ply_idx))

        for panel_idx in range(1, sst.cols):
            issues.extend(self._validate_transition(sst, panel_idx - 1, panel_idx))

        is_valid = all(i.severity != "error" for i in issues)

        return BlendingResult(is_valid=is_valid, issues=issues)

    def _validate_ply_row(self, sst: "SST", ply_idx: int) -> List[BlendingIssue]:
        """Validate a single ply across all panels."""
        issues: List[BlendingIssue] = []
        row = sst.get_row(ply_idx)

        first_angle = None
        first_drop = None

        for panel_idx, cell in enumerate(row):
            if cell.is_active:
                if first_angle is None:
                    first_angle = cell.angle
                elif cell.angle != first_angle:
                    issues.append(
                        BlendingIssue(
                            issue_type="angle_change",
                            ply_index=ply_idx,
                            from_panel=0,
                            to_panel=panel_idx,
                            message=f"Angle changed from {first_angle.value}° to {cell.angle.value}°",
                            severity="error",
                        )
                    )

                if first_drop is not None:
                    issues.append(
                        BlendingIssue(
                            issue_type="discontinuity",
                            ply_index=ply_idx,
                            from_panel=first_drop,
                            to_panel=panel_idx,
                            message=f"Ply reappeared after being dropped at P{first_drop}",
                            severity="error",
                        )
                    )
            else:
                if first_drop is None:
                    first_drop = panel_idx

        return issues

    def _validate_transition(self, sst: "SST", from_panel: int, to_panel: int) -> List[BlendingIssue]:
        """Validate transition between two adjacent panels."""
        issues: List[BlendingIssue] = []

        from_count = sum(1 for cell in sst.get_column(from_panel) if cell.is_active)
        to_count = sum(1 for cell in sst.get_column(to_panel) if cell.is_active)

        if to_count > from_count:
            issues.append(
                BlendingIssue(
                    issue_type="ply_count",
                    ply_index=-1,
                    from_panel=from_panel,
                    to_panel=to_panel,
                    message=f"Panel {to_panel} has more plies ({to_count}) than Panel {from_panel} ({from_count})",
                    severity="error",
                )
            )

        return issues

    def validate_guide_compatibility(self, guide_laminate: "Laminate", panel_set: "PanelSet") -> BlendingResult:
        """Validate that guide laminate is compatible with panel set."""
        issues: List[BlendingIssue] = []

        if guide_laminate.ply_count < panel_set.max_plies:
            issues.append(
                BlendingIssue(
                    issue_type="guide_too_thin",
                    ply_index=-1,
                    from_panel=-1,
                    to_panel=0,
                    message=f"Guide laminate ({guide_laminate.ply_count} plies) smaller than max panel ({panel_set.max_plies})",
                    severity="error",
                )
            )

        if guide_laminate.ply_count != panel_set.max_plies:
            issues.append(
                BlendingIssue(
                    issue_type="guide_mismatch",
                    ply_index=-1,
                    from_panel=-1,
                    to_panel=0,
                    message=f"Guide laminate ({guide_laminate.ply_count} plies) doesn't match max panel ({panel_set.max_plies})",
                    severity="warning",
                )
            )

        is_valid = all(i.severity != "error" for i in issues)
        return BlendingResult(is_valid=is_valid, issues=issues)


class BlendingOptimizer:
    """
    Optimizes ply drops for best blending across panels.
    """

    def __init__(self, validator: Optional[BlendingValidator] = None):
        self.validator = validator or BlendingValidator()

    def optimize_drop_order(
        self, guide_laminate: "Laminate", panel_set: "PanelSet", constraints: Optional[Dict] = None
    ) -> List[int]:
        """Determine optimal order for dropping plies."""
        n = guide_laminate.ply_count
        mid = n // 2

        drop_scores: List[tuple[int, float]] = []

        for i in range(mid):
            score = self._calculate_drop_score(guide_laminate, i, mid, constraints)
            drop_scores.append((i, score))

        drop_scores.sort(key=lambda x: x[1], reverse=True)

        return [idx for idx, _ in drop_scores]

    def _calculate_drop_score(
        self, laminate: "Laminate", ply_idx: int, mid_plane: int, constraints: Optional[Dict]
    ) -> float:
        """Calculate drop priority score for a ply."""
        n = laminate.ply_count

        dist_from_mid = abs(ply_idx - mid_plane)
        dist_from_surface = min(ply_idx, n - 1 - ply_idx)

        score = 100.0

        if dist_from_surface < 2:
            score -= 50

        score -= dist_from_mid * 2
        score += dist_from_surface * 1.5

        if constraints and ply_idx in constraints.get("protected_plies", []):
            score -= 1000

        return score
