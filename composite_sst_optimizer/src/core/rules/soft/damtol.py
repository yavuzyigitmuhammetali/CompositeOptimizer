"""
Damage Tolerance Rule - Soft Constraint

Prevents 0° plies on outer surfaces to improve impact resistance.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, List

from ..base import LaminateRule, RuleResult, ViolationSeverity
from ...constants import RulePriority, PenaltyWeights, Angle

if TYPE_CHECKING:
    from ...models.laminate import Laminate


class DamageToleranceRule(LaminateRule):
    """
    Prevents 0° (and optionally 90°) plies on outer surfaces.
    
    Preferred surface plies: ±45°
    
    Physical basis:
    - 0° surface plies are prone to fiber splitting under impact
    - Delamination initiates more easily at 0° surfaces
    - ±45° provides better impact energy absorption
    
    Priority: SOFT_MEDIUM
    """

    def __init__(self, protected_plies: int = 1, prohibit_90: bool = False, enabled: bool = True):
        super().__init__(
            name="Damage Tolerance",
            rule_id="DAMTOL",
            priority=RulePriority.SOFT_MEDIUM,
            weight=PenaltyWeights.DAMAGE_TOLERANCE,
            enabled=enabled,
        )
        self.protected_plies = protected_plies
        self.prohibit_90 = prohibit_90

        # Build prohibited angles set
        self.prohibited_angles = {Angle.DEG_0}
        if prohibit_90:
            self.prohibited_angles.add(Angle.DEG_90)

    def check_laminate(self, laminate: Laminate) -> RuleResult:
        """
        Check if prohibited angles are on outer surfaces.
        
        Returns:
            RuleResult with violations at surface positions
        """
        if not self.enabled:
            return RuleResult(rule_name=self.name, passed=True)

        if laminate.ply_count < 2:
            return RuleResult(rule_name=self.name, passed=True, checked_items=0)

        violations = []
        n = laminate.ply_count

        # Check top surface plies
        for i in range(min(self.protected_plies, n // 2)):
            if laminate[i].angle in self.prohibited_angles:
                violation = self.create_violation(
                    message=f"{laminate[i].angle.value}° on top surface (index {i})",
                    positions=[i],
                    severity=ViolationSeverity.MODERATE,
                    details={
                        "surface": "top",
                        "index": i,
                        "angle": laminate[i].angle.value,
                        "recommended": "±45°",
                    },
                    can_repair=True,
                )
                violations.append(violation)

        # Check bottom surface plies
        for i in range(max(0, n - self.protected_plies), n):
            if laminate[i].angle in self.prohibited_angles:
                violation = self.create_violation(
                    message=f"{laminate[i].angle.value}° on bottom surface (index {i})",
                    positions=[i],
                    severity=ViolationSeverity.MODERATE,
                    details={
                        "surface": "bottom",
                        "index": i,
                        "angle": laminate[i].angle.value,
                        "recommended": "±45°",
                    },
                    can_repair=True,
                )
                violations.append(violation)

        passed = len(violations) == 0
        checked_items = min(self.protected_plies * 2, n)
        score = 1.0 - (len(violations) / max(1, checked_items))

        return RuleResult(
            rule_name=self.name,
            passed=passed,
            violations=violations,
            score=max(0.0, score),
            checked_items=checked_items,
        )
