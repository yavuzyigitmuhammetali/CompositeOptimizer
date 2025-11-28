"""
Ten Percent Rule - Soft Constraint

Ensures minimum 10% of plies in each principal direction.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Dict

from ..base import LaminateRule, RuleResult, ViolationSeverity
from ...constants import RulePriority, PenaltyWeights, Angle, Defaults

if TYPE_CHECKING:
    from ...models.laminate import Laminate


class TenPercentRule(LaminateRule):
    """
    Ensures minimum percentage of each angle.
    
    Standard: At least 10% of plies in each of 0°, 90°, +45°, -45°
    
    Physical basis:
    - Prevents matrix-dominated failure modes
    - Provides resistance to secondary loads
    - Ensures damage tolerance in all directions
    
    Priority: SOFT_MEDIUM
    """

    def __init__(self, min_percentage: float = Defaults.MIN_PERCENTAGE_PER_ANGLE, enabled: bool = True):
        super().__init__(
            name="Ten Percent Rule",
            rule_id="10PCT",
            priority=RulePriority.SOFT_MEDIUM,
            weight=PenaltyWeights.TEN_PERCENT,
            enabled=enabled,
        )
        self.min_percentage = min_percentage

    def check_laminate(self, laminate: Laminate) -> RuleResult:
        """
        Check if all angles meet minimum percentage.
        
        Returns:
            RuleResult with violations for under-represented angles
        """
        if not self.enabled:
            return RuleResult(rule_name=self.name, passed=True)

        if laminate.ply_count < 4:
            # Cannot satisfy 10% with fewer than 4 plies (need 1 of each)
            return RuleResult(rule_name=self.name, passed=True, checked_items=0)

        violations = []
        percentages = laminate.get_angle_percentages()

        for angle in Angle.all_angles():
            percentage = percentages[angle]

            if percentage < self.min_percentage:
                deficit = self.min_percentage - percentage
                min_required = int(laminate.ply_count * self.min_percentage)
                actual_count = laminate.count_angle(angle)

                # Find positions of this angle
                positions = [i for i, ply in enumerate(laminate.plies) if ply.angle == angle]

                violation = self.create_violation(
                    message=f"{angle.value}° at {percentage*100:.1f}% (need {self.min_percentage*100:.0f}%): {actual_count}/{laminate.ply_count}",
                    positions=positions,
                    severity=self._get_severity(deficit),
                    details={
                        "angle": angle.value,
                        "percentage": percentage,
                        "min_required_percentage": self.min_percentage,
                        "actual_count": actual_count,
                        "min_required_count": min_required,
                        "deficit_percentage": deficit,
                    },
                    can_repair=True,
                )
                violations.append(violation)

        passed = len(violations) == 0

        # Score: average of how well each angle meets requirement
        scores = []
        for angle in Angle.all_angles():
            pct = percentages[angle]
            scores.append(min(1.0, pct / self.min_percentage))
        score = sum(scores) / len(scores)

        return RuleResult(
            rule_name=self.name,
            passed=passed,
            violations=violations,
            score=score,
            checked_items=len(Angle.all_angles()),
        )

    def _get_severity(self, deficit: float) -> ViolationSeverity:
        """Determine severity based on percentage deficit."""
        if deficit < 0.03:  # Less than 3% below target
            return ViolationSeverity.MINOR
        elif deficit < 0.06:
            return ViolationSeverity.MODERATE
        elif deficit < self.min_percentage:  # Completely missing
            return ViolationSeverity.SEVERE
        else:
            return ViolationSeverity.CRITICAL

    def get_angle_status(self, laminate: Laminate) -> Dict[Angle, dict]:
        """
        Get detailed status for each angle.
        
        Returns:
            Dict mapping angle to status info
        """
        percentages = laminate.get_angle_percentages()
        counts = laminate.get_angle_counts()

        status: Dict[Angle, dict] = {}
        for angle in Angle.all_angles():
            meets_requirement = percentages[angle] >= self.min_percentage
            status[angle] = {
                "count": counts[angle],
                "percentage": percentages[angle],
                "meets_requirement": meets_requirement,
                "deficit": max(0, self.min_percentage - percentages[angle]),
            }

        return status
