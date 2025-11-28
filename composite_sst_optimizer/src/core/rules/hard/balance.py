"""
Balance Rule - Hard Constraint

Ensures equal count of +45° and -45° plies.
This guarantees A16 = A26 = 0 (no extension-shear coupling).
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from ..base import LaminateRule, RuleResult, ViolationSeverity
from ...constants import RulePriority, PenaltyWeights, Angle

if TYPE_CHECKING:
    from ...models.laminate import Laminate


class BalanceRule(LaminateRule):
    """
    Enforces balance between +45° and -45° plies.
    
    A balanced laminate has count(+45°) = count(-45°).
    This ensures A16 = A26 = 0 in the stiffness matrix,
    preventing extension-shear coupling.
    
    Note: 0° and 90° plies don't need balancing (self-balanced).
    
    Priority: HARD_CRITICAL (must satisfy)
    """

    def __init__(self, enabled: bool = True):
        super().__init__(
            name="Balance",
            rule_id="BAL",
            priority=RulePriority.HARD_CRITICAL,
            weight=PenaltyWeights.BALANCE,
            enabled=enabled,
        )

    def check_laminate(self, laminate: Laminate) -> RuleResult:
        """
        Check if laminate is balanced (+45 count == -45 count).
        
        Returns:
            RuleResult with violation if unbalanced
        """
        if not self.enabled:
            return RuleResult(rule_name=self.name, passed=True)

        if laminate.is_empty:
            return RuleResult(rule_name=self.name, passed=True, checked_items=0)

        violations = []

        plus45_count = laminate.count_angle(Angle.DEG_45)
        minus45_count = laminate.count_angle(Angle.DEG_NEG45)

        imbalance = plus45_count - minus45_count

        if imbalance != 0:
            # Find positions of excess angle
            excess_angle = Angle.DEG_45 if imbalance > 0 else Angle.DEG_NEG45
            excess_positions = [
                i
                for i, ply in enumerate(laminate.plies)
                if ply.angle == excess_angle
            ]

            violation = self.create_violation(
                message=f"Unbalanced laminate: +45°={plus45_count}, -45°={minus45_count} (diff={abs(imbalance)})",
                positions=excess_positions[: abs(imbalance)],  # Only mark excess
                severity=ViolationSeverity.CRITICAL,
                details={
                    "plus45_count": plus45_count,
                    "minus45_count": minus45_count,
                    "imbalance": imbalance,
                },
                can_repair=True,
            )
            violations.append(violation)

        passed = len(violations) == 0
        total_off_axis = plus45_count + minus45_count
        score = 1.0 - (abs(imbalance) / max(1, total_off_axis))

        return RuleResult(
            rule_name=self.name,
            passed=passed,
            violations=violations,
            score=max(0.0, score),
            checked_items=total_off_axis,
        )

    def get_imbalance(self, laminate: Laminate) -> int:
        """
        Get the balance imbalance value.
        
        Returns:
            Positive: more +45° than -45°
            Negative: more -45° than +45°
            Zero: balanced
        """
        return laminate.get_balance_deficit()
