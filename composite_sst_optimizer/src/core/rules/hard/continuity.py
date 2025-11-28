"""
Continuity Rule - Hard Constraint (SST-level)

Ensures plies maintain continuity across panel transitions.
A ply cannot appear in a thin panel if it's dropped in a thicker panel.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, List

from ..base import SSTRule, RuleResult, RuleViolation, ViolationSeverity
from ...constants import RulePriority, PenaltyWeights

if TYPE_CHECKING:
    from ...models.sst import SST


class ContinuityRule(SSTRule):
    """
    Enforces ply continuity across panel transitions.
    
    Rules:
    1. If a ply exists in panel N, it must exist in all panels 0 to N-1
    2. A ply cannot "reappear" after being dropped
    3. Ply angles must be consistent across all panels
    
    This ensures smooth load transfer and manufacturability.
    
    Priority: HARD_STRUCTURAL (must satisfy)
    """

    def __init__(self, enabled: bool = True):
        super().__init__(
            name="Continuity",
            rule_id="CONT",
            priority=RulePriority.HARD_STRUCTURAL,
            weight=PenaltyWeights.CONTINUITY,
            enabled=enabled,
        )

    def check_sst(self, sst: SST) -> RuleResult:
        """
        Check ply continuity across all panels.
        
        Returns:
            RuleResult with violations at discontinuous plies
        """
        if not self.enabled:
            return RuleResult(rule_name=self.name, passed=True)

        violations: List[RuleViolation] = []
        checked_items = 0

        # Check each ply row
        for ply_idx in range(sst.rows):
            row = sst.get_row(ply_idx)
            checked_items += len(row) - 1  # Check transitions

            # Track state across panels
            first_drop_panel = None
            reference_angle = None

            for panel_idx, cell in enumerate(row):
                if cell.is_active:
                    # Ply is present
                    if first_drop_panel is not None:
                        # ERROR: Ply reappeared after being dropped
                        violation = self.create_violation(
                            message=f"Ply {ply_idx} discontinuous: dropped at P{first_drop_panel}, reappears at P{panel_idx}",
                            positions=[ply_idx],
                            panels=[first_drop_panel, panel_idx],
                            severity=ViolationSeverity.CRITICAL,
                            details={
                                "ply_index": ply_idx,
                                "drop_panel": first_drop_panel,
                                "reappear_panel": panel_idx,
                            },
                            can_repair=False,  # Physical impossibility
                        )
                        violations.append(violation)

                    # Check angle consistency
                    if reference_angle is None:
                        reference_angle = cell.angle
                    elif cell.angle != reference_angle:
                        violation = self.create_violation(
                            message=f"Ply {ply_idx} angle mismatch: {reference_angle.value}° at P0 vs {cell.angle.value}° at P{panel_idx}",
                            positions=[ply_idx],
                            panels=[0, panel_idx],
                            severity=ViolationSeverity.CRITICAL,
                            details={
                                "ply_index": ply_idx,
                                "expected_angle": reference_angle.value,
                                "actual_angle": cell.angle.value,
                                "panel": panel_idx,
                            },
                            can_repair=False,  # Would change structural properties
                        )
                        violations.append(violation)
                else:
                    # Ply is dropped
                    if first_drop_panel is None:
                        first_drop_panel = panel_idx

        passed = len(violations) == 0
        score = 1.0 - (len(violations) / max(1, checked_items))

        return RuleResult(
            rule_name=self.name,
            passed=passed,
            violations=violations,
            score=max(0.0, score),
            checked_items=checked_items,
        )

    def find_discontinuities(self, sst: SST) -> List[dict]:
        """
        Find all discontinuity issues in SST.
        
        Returns:
            List of discontinuity descriptions
        """
        issues = []

        for ply_idx in range(sst.rows):
            row = sst.get_row(ply_idx)

            dropped = False
            drop_panel = None

            for panel_idx, cell in enumerate(row):
                if cell.is_dropped and not dropped:
                    dropped = True
                    drop_panel = panel_idx
                elif cell.is_active and dropped:
                    issues.append(
                        {
                            "ply_index": ply_idx,
                            "drop_panel": drop_panel,
                            "reappear_panel": panel_idx,
                            "type": "discontinuity",
                        }
                    )

        return issues
