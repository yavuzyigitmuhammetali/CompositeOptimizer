"""
Grouping Rule - Soft Constraint

Controls dispersion of ±45° plies to minimize bending-twisting coupling.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, List, Tuple

from ..base import LaminateRule, RuleResult, ViolationSeverity
from ...constants import RulePriority, PenaltyWeights, Angle

if TYPE_CHECKING:
    from ...models.laminate import Laminate


class GroupingRule(LaminateRule):
    """
    Controls ±45° ply distribution throughout the laminate.
    
    Goal: Keep ±45° pairs reasonably distributed, not clustered.
    Adjacent ±45 pairs increase D16/D26 (bending-twisting coupling).
    
    Physical basis:
    - Distributed ±45° minimizes coupling effects
    - Better load distribution
    - More uniform thermal behavior
    
    Priority: SOFT_LOW
    """

    def __init__(self, max_cluster_size: int = 4, enabled: bool = True):
        super().__init__(
            name="Grouping",
            rule_id="GROUP",
            priority=RulePriority.SOFT_LOW,
            weight=PenaltyWeights.GROUPING,
            enabled=enabled,
        )
        self.max_cluster_size = max_cluster_size

    def check_laminate(self, laminate: Laminate) -> RuleResult:
        """
        Check ±45° distribution.
        
        Returns:
            RuleResult with violations at excessive ±45 clusters
        """
        if not self.enabled:
            return RuleResult(rule_name=self.name, passed=True)

        violations = []

        # Find clusters of ±45 plies
        clusters = self._find_45_clusters(laminate)

        for start_idx, length in clusters:
            if length > self.max_cluster_size:
                positions = list(range(start_idx, start_idx + length))

                violation = self.create_violation(
                    message=f"±45° cluster of {length} plies at index {start_idx}",
                    positions=positions,
                    severity=ViolationSeverity.MINOR,
                    details={
                        "start_index": start_idx,
                        "cluster_size": length,
                        "max_allowed": self.max_cluster_size,
                    },
                    can_repair=True,
                )
                violations.append(violation)

        passed = len(violations) == 0
        checked_items = len(clusters)
        score = 1.0 - (len(violations) / max(1, checked_items))

        return RuleResult(
            rule_name=self.name,
            passed=passed,
            violations=violations,
            score=max(0.0, score),
            checked_items=checked_items,
        )

    def _find_45_clusters(self, laminate: Laminate) -> List[Tuple[int, int]]:
        """
        Find consecutive runs of ±45° plies.
        
        Returns:
            List of (start_index, length) tuples
        """
        clusters: List[Tuple[int, int]] = []

        i = 0
        while i < laminate.ply_count:
            if laminate[i].angle in (Angle.DEG_45, Angle.DEG_NEG45):
                start = i
                while i < laminate.ply_count and laminate[i].angle in (Angle.DEG_45, Angle.DEG_NEG45):
                    i += 1
                clusters.append((start, i - start))
            else:
                i += 1

        return clusters
