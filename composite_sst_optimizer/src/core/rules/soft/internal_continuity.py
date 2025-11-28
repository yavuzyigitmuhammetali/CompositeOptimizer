"""
Internal Continuity Rule - Soft Constraint (SST-level)

Ensures continuous "bridge" plies exist between drop regions.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, List

from ..base import SSTRule, RuleResult, ViolationSeverity
from ...constants import RulePriority, PenaltyWeights, Defaults

if TYPE_CHECKING:
    from ...models.sst import SST


class InternalContinuityRule(SSTRule):
    """
    Requires continuous plies between drop regions.
    
    "Bridge ply" must exist every N consecutive drops.
    
    Physical basis:
    - Maintains structural integrity at drop zones
    - Provides load transfer paths
    - Prevents cascade failures
    
    Priority: SOFT_MEDIUM
    """

    def __init__(self, max_consecutive_drops: int = Defaults.INTERNAL_CONTINUITY_INTERVAL, enabled: bool = True):
        super().__init__(
            name="Internal Continuity",
            rule_id="INTCONT",
            priority=RulePriority.SOFT_MEDIUM,
            weight=PenaltyWeights.INTERNAL_CONTINUITY,
            enabled=enabled,
        )
        self.max_consecutive_drops = max_consecutive_drops

    def check_sst(self, sst: SST) -> RuleResult:
        """
        Check for bridge plies between drop regions.
        
        Returns:
            RuleResult with violations where bridge plies are missing
        """
        if not self.enabled:
            return RuleResult(rule_name=self.name, passed=True)

        violations = []
        checked_items = 0

        # For each transition, check vertical drop pattern
        for panel_idx in range(1, sst.cols):
            drops_in_sequence = 0
            last_drop_ply = -1

            for ply_idx in range(sst.rows):
                cell = sst.get_cell(ply_idx, panel_idx)
                prev_cell = sst.get_cell(ply_idx, panel_idx - 1)

                checked_items += 1

                # Is this ply dropped at this transition?
                if prev_cell.is_active and cell.is_dropped:
                    drops_in_sequence += 1
                    last_drop_ply = ply_idx

                    if drops_in_sequence > self.max_consecutive_drops:
                        violation = self.create_violation(
                            message=f"{drops_in_sequence} consecutive drops without bridge at P{panel_idx}",
                            positions=list(range(last_drop_ply - drops_in_sequence + 1, last_drop_ply + 1)),
                            panels=[panel_idx - 1, panel_idx],
                            severity=ViolationSeverity.MODERATE,
                            details={
                                "panel": panel_idx,
                                "consecutive_drops": drops_in_sequence,
                                "max_allowed": self.max_consecutive_drops,
                                "start_ply": last_drop_ply - drops_in_sequence + 1,
                                "end_ply": last_drop_ply,
                            },
                            can_repair=True,
                        )
                        violations.append(violation)
                else:
                    # Continuous ply - reset counter
                    if prev_cell.is_active and cell.is_active:
                        drops_in_sequence = 0

        passed = len(violations) == 0
        score = 1.0 - (len(violations) / max(1, checked_items // sst.rows))

        return RuleResult(
            rule_name=self.name,
            passed=passed,
            violations=violations,
            score=max(0.0, score),
            checked_items=checked_items,
        )
