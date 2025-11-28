"""
Delta-N Rule - Soft Constraint (SST-level)

Limits the ply count difference between adjacent panels.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from ..base import SSTRule, RuleResult, ViolationSeverity
from ...constants import RulePriority, PenaltyWeights, Defaults

if TYPE_CHECKING:
    from ...models.sst import SST


class DeltaNRule(SSTRule):
    """
    Limits thickness transition between adjacent panels.
    
    Industry standard: Maximum 4, 6, or 8 ply difference.
    
    Physical basis:
    - Constrains thickness variation
    - Smooths load redistribution
    - Reduces interlaminar stresses at transitions
    
    Priority: SOFT_MEDIUM
    """

    def __init__(self, max_delta: int = Defaults.MAX_DELTA_N, enabled: bool = True):
        super().__init__(
            name="Delta-N",
            rule_id="DELTAN",
            priority=RulePriority.SOFT_MEDIUM,
            weight=PenaltyWeights.DELTA_N,
            enabled=enabled,
        )
        self.max_delta = max_delta

    def check_sst(self, sst: SST) -> RuleResult:
        """
        Check ply count differences between adjacent panels.
        
        Returns:
            RuleResult with violations at excessive transitions
        """
        if not self.enabled:
            return RuleResult(rule_name=self.name, passed=True)

        violations = []
        transitions = sst.cols - 1

        ply_counts = sst.panel_set.get_ply_counts()

        for i in range(transitions):
            delta = ply_counts[i] - ply_counts[i + 1]

            if delta > self.max_delta:
                excess = delta - self.max_delta

                violation = self.create_violation(
                    message=f"Δn={delta} between P{i} ({ply_counts[i]}) and P{i+1} ({ply_counts[i+1]}) exceeds max {self.max_delta}",
                    positions=[],
                    panels=[i, i + 1],
                    severity=self._get_severity(excess),
                    details={
                        "from_panel": i,
                        "to_panel": i + 1,
                        "from_ply_count": ply_counts[i],
                        "to_ply_count": ply_counts[i + 1],
                        "delta": delta,
                        "max_allowed": self.max_delta,
                        "excess": excess,
                    },
                    can_repair=False,  # Panel counts are user-defined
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
        """Determine severity based on excess delta."""
        if excess <= 2:
            return ViolationSeverity.MINOR
        elif excess <= 4:
            return ViolationSeverity.MODERATE
        else:
            return ViolationSeverity.SEVERE
