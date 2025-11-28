"""
Symmetry Rule - Hard Constraint

Ensures laminate is symmetric about the mid-plane.
This is critical for preventing warping and ensuring [B] = 0.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from ..base import LaminateRule, RuleResult, ViolationSeverity
from ...constants import RulePriority, PenaltyWeights

if TYPE_CHECKING:
    from ...models.laminate import Laminate


class SymmetryRule(LaminateRule):
    """
    Enforces mid-plane symmetry in laminates.
    
    A symmetric laminate has ply[i] = ply[n-1-i] for all i.
    This ensures the B-matrix (coupling stiffness) is zero,
    preventing thermal warping and extension-bending coupling.
    
    Priority: HARD_CRITICAL (must satisfy)
    """

    def __init__(self, enabled: bool = True):
        super().__init__(
            name="Symmetry",
            rule_id="SYM",
            priority=RulePriority.HARD_CRITICAL,
            weight=PenaltyWeights.SYMMETRY,
            enabled=enabled,
        )

    def check_laminate(self, laminate: Laminate) -> RuleResult:
        """
        Check if laminate is symmetric about mid-plane.
        
        Returns:
            RuleResult with violations at asymmetric positions
        """
        if not self.enabled:
            return RuleResult(rule_name=self.name, passed=True)

        if laminate.is_empty:
            return RuleResult(rule_name=self.name, passed=True, checked_items=0)

        violations = []
        n = laminate.ply_count
        half = n // 2

        asymmetric_positions = []

        for i in range(half):
            mirror_idx = n - 1 - i

            if laminate[i].angle != laminate[mirror_idx].angle:
                asymmetric_positions.append(i)
                asymmetric_positions.append(mirror_idx)

        if asymmetric_positions:
            violation = self.create_violation(
                message=f"Laminate is not symmetric: {len(asymmetric_positions)//2} mismatched pairs",
                positions=asymmetric_positions,
                severity=ViolationSeverity.CRITICAL,
                details={
                    "mismatched_pairs": len(asymmetric_positions) // 2,
                    "ply_count": n,
                },
                can_repair=True,
            )
            violations.append(violation)

        passed = len(violations) == 0
        score = 1.0 - (len(asymmetric_positions) / max(1, n))

        return RuleResult(
            rule_name=self.name,
            passed=passed,
            violations=violations,
            score=max(0.0, score),
            checked_items=half,
        )

    def get_asymmetric_pairs(self, laminate: Laminate) -> list:
        """
        Get list of asymmetric position pairs.
        
        Returns:
            List of (index, mirror_index, angle1, angle2) tuples
        """
        pairs = []
        n = laminate.ply_count

        for i in range(n // 2):
            mirror_idx = n - 1 - i
            if laminate[i].angle != laminate[mirror_idx].angle:
                pairs.append(
                    (
                        i,
                        mirror_idx,
                        laminate[i].angle,
                        laminate[mirror_idx].angle,
                    )
                )

        return pairs
