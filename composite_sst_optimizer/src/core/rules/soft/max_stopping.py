"""
Max Stopping Rule - Soft Constraint (SST-level)

Limits the number of plies that can be dropped at the same panel transition.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from ..base import SSTRule, RuleResult, ViolationSeverity
from ...constants import RulePriority, PenaltyWeights, Defaults

if TYPE_CHECKING:
    from ...models.sst import SST


class MaxStoppingRule(SSTRule):
    """
    Limits simultaneous ply drops at panel transitions.
    
    Industry standard: Maximum 2 plies dropped at same location.
    
    Physical basis:
    - Reduces stress concentration at drop locations
    - Prevents fiber wrinkling during manufacturing
    - Avoids load path eccentricities
    
    Priority: SOFT_MEDIUM
    """

    def __init__(self, max_drops: int = Defaults.MAX_SIMULTANEOUS_DROPS, enabled: bool = True):
        super().__init__(
            name="Max Stopping",
            rule_id="MAXSTOP",
            priority=RulePriority.SOFT_MEDIUM,
            weight=PenaltyWeights.MAX_STOPPING,
            enabled=enabled,
        )
        self.max_drops = max_drops

    def check_sst(self, sst: SST) -> RuleResult:
        """
        Check for excessive simultaneous drops at transitions.
        
        Returns:
            RuleResult with violations at excessive drop locations
        """
        if not self.enabled:
            return RuleResult(rule_name=self.name, passed=True)

        violations = []
        transitions = sst.cols - 1  # Number of panel transitions

        for from_panel in range(transitions):
            to_panel = from_panel + 1

            drops = sst.get_drops_at_transition(from_panel, to_panel)
            drop_count = len(drops)

            if drop_count > self.max_drops:
                excess = drop_count - self.max_drops

                violation = self.create_violation(
                    message=f"{drop_count} drops at P{from_panel}→P{to_panel} transition (max: {self.max_drops})",
                    positions=drops,
                    panels=[from_panel, to_panel],
                    severity=self._get_severity(excess),
                    details={
                        "from_panel": from_panel,
                        "to_panel": to_panel,
                        "drop_count": drop_count,
                        "max_allowed": self.max_drops,
                        "dropped_plies": drops,
                        "excess": excess,
                    },
                    can_repair=True,
                )
                violations.append(violation)

        passed = len(violations) == 0
        score = 1.0 - (len(violations) / max(1, transitions))

        return RuleResult(
            rule_name=self.name,
            passed=passed,
            violations=violations,
            score=max(0.0, score),
            checked_items=transitions,
        )

    def _get_severity(self, excess: int) -> ViolationSeverity:
        """Determine severity based on excess drops."""
        if excess == 1:
            return ViolationSeverity.MINOR
        elif excess == 2:
            return ViolationSeverity.MODERATE
        else:
            return ViolationSeverity.SEVERE
