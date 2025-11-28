"""
Disorientation Rule - Soft Constraint

Limits angle change between adjacent plies to prevent
high interlaminar shear stresses.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, List

from ..base import LaminateRule, RuleResult, ViolationSeverity
from ...constants import RulePriority, PenaltyWeights, Defaults
from ...utils.angle_utils import calculate_angle_difference

if TYPE_CHECKING:
    from ...models.laminate import Laminate


class DisorientationRule(LaminateRule):
    """
    Limits angle change between adjacent plies.
    
    Industry standard: Maximum 45° change (some allow 60°).
    
    Physical basis:
    - Large angle changes create high interlaminar shear stresses
    - Risk of microcracking at interfaces
    - Edge delamination initiation
    
    Note: Uses wrap-around calculation for angles.
    E.g., 90° to -45° = 45° (not 135°)
    
    Priority: SOFT_HIGH
    """

    def __init__(self, max_angle_change: int = Defaults.MAX_DISORIENTATION, enabled: bool = True):
        super().__init__(
            name="Disorientation",
            rule_id="DISOR",
            priority=RulePriority.SOFT_HIGH,
            weight=PenaltyWeights.DISORIENTATION,
            enabled=enabled,
        )
        self.max_angle_change = max_angle_change

    def check_laminate(self, laminate: Laminate) -> RuleResult:
        """
        Check for excessive angle changes between adjacent plies.
        
        Returns:
            RuleResult with violations at excessive transitions
        """
        if not self.enabled:
            return RuleResult(rule_name=self.name, passed=True)

        if laminate.ply_count < 2:
            return RuleResult(rule_name=self.name, passed=True, checked_items=0)

        violations = []
        checked_items = laminate.ply_count - 1

        for i in range(1, laminate.ply_count):
            prev_angle = laminate[i - 1].angle.value
            curr_angle = laminate[i].angle.value

            diff = calculate_angle_difference(prev_angle, curr_angle)

            if diff > self.max_angle_change:
                excess = diff - self.max_angle_change

                violation = self.create_violation(
                    message=f"{diff}° angle change between index {i-1} ({prev_angle}°) and {i} ({curr_angle}°)",
                    positions=[i - 1, i],
                    severity=self._get_severity(diff),
                    details={
                        "from_index": i - 1,
                        "to_index": i,
                        "from_angle": prev_angle,
                        "to_angle": curr_angle,
                        "angle_change": diff,
                        "max_allowed": self.max_angle_change,
                        "excess": excess,
                    },
                    can_repair=True,
                )
                violations.append(violation)

        passed = len(violations) == 0

        # Score based on worst violation
        if violations:
            max_excess = max(v.details["excess"] for v in violations)
            score = 1.0 - (max_excess / 90)  # 90° is worst possible
        else:
            score = 1.0

        return RuleResult(
            rule_name=self.name,
            passed=passed,
            violations=violations,
            score=max(0.0, score),
            checked_items=checked_items,
        )

    def _get_severity(self, angle_diff: int) -> ViolationSeverity:
        """Determine severity based on angle difference."""
        if angle_diff <= 60:
            return ViolationSeverity.MINOR
        elif angle_diff <= 75:
            return ViolationSeverity.MODERATE
        else:
            return ViolationSeverity.SEVERE

    def get_violations_fast(self, laminate: Laminate) -> List[int]:
        """
        Fast violation detection using numpy.
        
        Returns:
            List of indices where violations occur (at second ply)
        """
        from ...utils.angle_utils import find_disorientation_violations

        angles_array = laminate.angles_array
        return find_disorientation_violations(angles_array, self.max_angle_change).tolist()
