"""
Contiguity Rule - Soft Constraint

Limits consecutive plies of the same angle to prevent
interlaminar stress concentration and matrix cracking.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, List, Tuple

from ..base import LaminateRule, RuleResult, ViolationSeverity
from ...constants import RulePriority, PenaltyWeights, Defaults

if TYPE_CHECKING:
    from ...models.laminate import Laminate


class ContiguityRule(LaminateRule):
    """
    Limits consecutive plies of the same angle.
    
    Industry standard: Maximum 4 consecutive plies (conservative: 3).
    
    Physical basis:
    - Thick ply blocks create high interlaminar stresses
    - Increases transverse cracking susceptibility
    - "Ply blocking" increases delamination risk
    
    Priority: SOFT_HIGH
    """

    def __init__(self, max_consecutive: int = Defaults.MAX_CONTIGUITY, enabled: bool = True):
        super().__init__(
            name="Contiguity",
            rule_id="CONTIG",
            priority=RulePriority.SOFT_HIGH,
            weight=PenaltyWeights.CONTIGUITY,
            enabled=enabled,
        )
        self.max_consecutive = max_consecutive

    def check_laminate(self, laminate: Laminate) -> RuleResult:
        """
        Check for excessive consecutive same-angle plies.
        
        Returns:
            RuleResult with violations at excessive runs
        """
        if not self.enabled:
            return RuleResult(rule_name=self.name, passed=True)

        if laminate.ply_count < 2:
            return RuleResult(rule_name=self.name, passed=True, checked_items=0)

        violations = []
        runs = laminate.get_consecutive_runs()
        checked_items = len(runs)

        for angle, start_idx, length in runs:
            if length > self.max_consecutive:
                excess = length - self.max_consecutive

                # Mark all positions in the excessive run
                positions = list(range(start_idx, start_idx + length))

                violation = self.create_violation(
                    message=f"{length} consecutive {angle.value}° plies at index {start_idx} (max: {self.max_consecutive})",
                    positions=positions,
                    severity=self._get_severity(excess),
                    details={
                        "angle": angle.value,
                        "start_index": start_idx,
                        "run_length": length,
                        "max_allowed": self.max_consecutive,
                        "excess": excess,
                    },
                    can_repair=True,
                )
                violations.append(violation)

        passed = len(violations) == 0

        # Score: penalize based on total excess
        total_excess = sum(max(0, length - self.max_consecutive) for _, _, length in runs)
        score = 1.0 - (total_excess / max(1, laminate.ply_count))

        return RuleResult(
            rule_name=self.name,
            passed=passed,
            violations=violations,
            score=max(0.0, score),
            checked_items=checked_items,
        )

    def _get_severity(self, excess: int) -> ViolationSeverity:
        """Determine severity based on excess count."""
        if excess == 1:
            return ViolationSeverity.MINOR
        elif excess == 2:
            return ViolationSeverity.MODERATE
        elif excess <= 4:
            return ViolationSeverity.SEVERE
        else:
            return ViolationSeverity.CRITICAL

    def find_all_runs(self, laminate: Laminate) -> List[Tuple[int, int, int, bool]]:
        """
        Find all consecutive runs with violation status.
        
        Returns:
            List of (angle_value, start_idx, length, is_violation)
        """
        runs = laminate.get_consecutive_runs()
        return [
            (angle.value, start, length, length > self.max_consecutive) for angle, start, length in runs
        ]
