"""
Covering Rule - Soft Constraint (SST-level)

Ensures outer plies are continuous (not dropped) across all panels.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, List

from ..base import SSTRule, RuleResult, ViolationSeverity
from ...constants import RulePriority, PenaltyWeights

if TYPE_CHECKING:
    from ...models.sst import SST


class CoveringRule(SSTRule):
    """
    Ensures outer surface plies are continuous across all panels.
    
    The outermost plies on both surfaces should never be dropped.
    They "cover" all internal ply drops for protection.
    
    Physical basis:
    - Protects internal plies from damage
    - Prevents splintering at ply drop edges
    - Shields primary load-carrying plies
    
    Priority: SOFT_HIGH (close to hard constraint in practice)
    """

    def __init__(self, protected_ply_count: int = 1, enabled: bool = True):
        super().__init__(
            name="Covering",
            rule_id="COVER",
            priority=RulePriority.SOFT_HIGH,
            weight=PenaltyWeights.COVERING,
            enabled=enabled,
        )
        self.protected_ply_count = protected_ply_count

    def check_sst(self, sst: SST) -> RuleResult:
        """
        Check that outer plies are never dropped.
        
        Returns:
            RuleResult with violations at dropped surface plies
        """
        if not self.enabled:
            return RuleResult(rule_name=self.name, passed=True)

        violations = []
        max_plies = sst.rows

        # Top surface plies (indices 0 to protected_ply_count-1)
        for ply_idx in range(min(self.protected_ply_count, max_plies // 2)):
            row = sst.get_row(ply_idx)

            for panel_idx, cell in enumerate(row):
                if cell.is_dropped:
                    violation = self.create_violation(
                        message=f"Top surface ply {ply_idx} dropped at panel {panel_idx}",
                        positions=[ply_idx],
                        panels=[panel_idx],
                        severity=ViolationSeverity.SEVERE,
                        details={
                            "surface": "top",
                            "ply_index": ply_idx,
                            "panel_index": panel_idx,
                        },
                        can_repair=True,
                    )
                    violations.append(violation)

        # Bottom surface plies (indices max_plies-protected to max_plies-1)
        for ply_idx in range(max(0, max_plies - self.protected_ply_count), max_plies):
            row = sst.get_row(ply_idx)

            for panel_idx, cell in enumerate(row):
                if cell.is_dropped:
                    violation = self.create_violation(
                        message=f"Bottom surface ply {ply_idx} dropped at panel {panel_idx}",
                        positions=[ply_idx],
                        panels=[panel_idx],
                        severity=ViolationSeverity.SEVERE,
                        details={
                            "surface": "bottom",
                            "ply_index": ply_idx,
                            "panel_index": panel_idx,
                        },
                        can_repair=True,
                    )
                    violations.append(violation)

        passed = len(violations) == 0
        checked_items = self.protected_ply_count * 2 * sst.cols
        score = 1.0 - (len(violations) / max(1, checked_items))

        return RuleResult(
            rule_name=self.name,
            passed=passed,
            violations=violations,
            score=max(0.0, score),
            checked_items=checked_items,
        )
