"""
User Lock Rule - Priority Level 1

Enforces user-specified locked positions and target counts.
User constraints are THE HIGHEST optimization priority (after physical impossibility).
"""
from __future__ import annotations

from typing import TYPE_CHECKING, List, Dict

from ..base import SSTRule, LaminateRule, RuleResult, RuleViolation, ViolationSeverity
from ...constants import RulePriority, Angle

if TYPE_CHECKING:
    from ...models.sst import SST
    from ...models.laminate import Laminate
    from ...models.user_constraints import UserConstraints


class UserLockPositionRule(SSTRule):
    """
    Enforces user-locked positions in the SST matrix.
    
    When a user locks a specific cell to a specific angle,
    that MUST be respected - it's higher priority than any
    other rule except physical impossibility.
    
    Priority: USER_LOCKED (highest after physical)
    """

    def __init__(self, constraints: "UserConstraints"):
        super().__init__(
            name="User Locked Positions",
            rule_id="ULOCK",
            priority=RulePriority.USER_LOCKED,
            weight=float("inf"),  # Must satisfy
            enabled=True,
        )
        self.constraints = constraints

    def check_sst(self, sst: SST) -> RuleResult:
        """
        Verify all user-locked positions are satisfied.
        
        Returns:
            RuleResult with violations at mismatched locks
        """
        violations: List[RuleViolation] = []

        for lock in self.constraints.matrix_locks:
            cell = sst.get_cell(lock.ply_index, lock.panel_index)

            # Check if cell matches lock
            if cell.is_dropped:
                # User locked a position that's dropped - violation
                violation = self.create_violation(
                    message=f"Locked position ({lock.ply_index}, P{lock.panel_index}) is dropped",
                    positions=[lock.ply_index],
                    panels=[lock.panel_index],
                    severity=ViolationSeverity.CRITICAL,
                    details={
                        "ply_index": lock.ply_index,
                        "panel_index": lock.panel_index,
                        "expected_angle": lock.angle.value,
                        "actual_state": "dropped",
                    },
                    can_repair=False,
                )
                violations.append(violation)
            elif cell.angle != lock.angle:
                # Angle mismatch - violation
                violation = self.create_violation(
                    message=f"Locked position ({lock.ply_index}, P{lock.panel_index}): expected {lock.angle.value}°, got {cell.angle.value}°",
                    positions=[lock.ply_index],
                    panels=[lock.panel_index],
                    severity=ViolationSeverity.CRITICAL,
                    details={
                        "ply_index": lock.ply_index,
                        "panel_index": lock.panel_index,
                        "expected_angle": lock.angle.value,
                        "actual_angle": cell.angle.value,
                    },
                    can_repair=True,
                )
                violations.append(violation)

        passed = len(violations) == 0
        total_locks = len(self.constraints.matrix_locks)
        score = 1.0 - (len(violations) / max(1, total_locks))

        return RuleResult(
            rule_name=self.name,
            passed=passed,
            violations=violations,
            score=score,
            checked_items=total_locks,
        )


class UserTargetCountRule(LaminateRule):
    """
    Enforces user-specified angle count targets per panel.
    
    When user specifies "Panel 1 must have 8x +45°", that's
    a hard requirement for that panel.
    
    Priority: USER_LOCKED
    """

    def __init__(self, panel_index: int, targets: Dict[Angle, int]):
        super().__init__(
            name=f"User Targets P{panel_index}",
            rule_id=f"UTARGET_P{panel_index}",
            priority=RulePriority.USER_LOCKED,
            weight=float("inf"),
            enabled=True,
        )
        self.panel_index = panel_index
        self.targets = targets  # {Angle: required_count}

    def check_laminate(self, laminate: Laminate) -> RuleResult:
        """
        Verify laminate meets target counts.
        
        Returns:
            RuleResult with violations for mismatched counts
        """
        violations: List[RuleViolation] = []
        actual_counts = laminate.get_angle_counts()

        for angle, target in self.targets.items():
            if target == 0:
                continue  # 0 means "no constraint"

            actual = actual_counts[angle]

            if actual != target:
                # Find positions of this angle
                positions = [i for i, ply in enumerate(laminate.plies) if ply.angle == angle]

                violation = self.create_violation(
                    message=f"P{self.panel_index}: {angle.value}° count is {actual}, target is {target}",
                    positions=positions,
                    panels=[self.panel_index],
                    severity=ViolationSeverity.CRITICAL,
                    details={
                        "panel": self.panel_index,
                        "angle": angle.value,
                        "actual_count": actual,
                        "target_count": target,
                        "difference": actual - target,
                    },
                    can_repair=True,
                )
                violations.append(violation)

        passed = len(violations) == 0
        checked_angles = sum(1 for t in self.targets.values() if t > 0)
        score = 1.0 - (len(violations) / max(1, checked_angles))

        return RuleResult(
            rule_name=self.name,
            passed=passed,
            violations=violations,
            score=score,
            checked_items=checked_angles,
        )
