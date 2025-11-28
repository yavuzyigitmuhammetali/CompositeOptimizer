"""
Staggering Rule - Soft Constraint (SST-level)

Ensures ply drops are spatially distributed (staggered).
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from ..base import SSTRule, RuleResult, ViolationSeverity
from ...constants import RulePriority, PenaltyWeights

if TYPE_CHECKING:
    from ...models.sst import SST


class StaggeringRule(SSTRule):
    """
    Ensures ply drops are staggered (not clustered).
    
    Drops should be distributed throughout the laminate thickness,
    not all at the same vertical position.
    
    Physical basis:
    - Distributes stress concentrations
    - Follows 20:1 taper ratio guideline
    - Prevents localized weakness
    
    Priority: SOFT_LOW
    """

    def __init__(self, min_stagger_distance: int = 2, enabled: bool = True):
        super().__init__(
            name="Staggering",
            rule_id="STAG",
            priority=RulePriority.SOFT_LOW,
            weight=PenaltyWeights.STAGGERING,
            enabled=enabled,
        )
        self.min_stagger_distance = min_stagger_distance

    def check_sst(self, sst: SST) -> RuleResult:
        """
        Check that drops are staggered across transitions.
        
        Returns:
            RuleResult with violations at clustered drops
        """
        if not self.enabled:
            return RuleResult(rule_name=self.name, passed=True)

        violations = []
        checked_items = 0

        for panel_idx in range(1, sst.cols):
            drops = sst.get_drops_at_transition(panel_idx - 1, panel_idx)

            if len(drops) < 2:
                continue

            checked_items += len(drops)

            # Sort drop positions
            drops_sorted = sorted(drops)

            # Check spacing between consecutive drops
            for i in range(1, len(drops_sorted)):
                spacing = drops_sorted[i] - drops_sorted[i - 1]

                if spacing < self.min_stagger_distance:
                    violation = self.create_violation(
                        message=f"Drops at plies {drops_sorted[i-1]} and {drops_sorted[i]} too close (spacing={spacing})",
                        positions=[drops_sorted[i - 1], drops_sorted[i]],
                        panels=[panel_idx - 1, panel_idx],
                        severity=ViolationSeverity.MINOR,
                        details={
                            "from_panel": panel_idx - 1,
                            "to_panel": panel_idx,
                            "drop_positions": drops_sorted,
                            "spacing": spacing,
                            "min_required": self.min_stagger_distance,
                        },
                        can_repair=True,
                    )
                    violations.append(violation)

        passed = len(violations) == 0
        score = 1.0 - (len(violations) / max(1, checked_items))

        return RuleResult(
            rule_name=self.name,
            passed=passed,
            violations=violations,
            score=max(0.0, score),
            checked_items=checked_items,
        )
