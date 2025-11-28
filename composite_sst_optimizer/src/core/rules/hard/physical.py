"""
Physical Impossibility Rule - Level 0

Catches configurations that are physically impossible to manufacture.
These must be caught BEFORE optimization begins.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, List, Tuple

from ..base import SSTRule, RuleResult, RuleViolation, ViolationSeverity
from ...constants import RulePriority

if TYPE_CHECKING:
    from ...models.sst import SST
    from ...models.user_constraints import UserConstraints


class PhysicalRule(SSTRule):
    """
    Detects physically impossible configurations.
    
    Physical impossibilities include:
    1. "Sandwich drop": [angle, drop, angle] - cannot have drop between active plies
    2. Ply count inconsistencies
    3. Invalid panel transitions
    
    Priority: PHYSICAL_IMPOSSIBLE (validation error, not optimization)
    """

    def __init__(self):
        super().__init__(
            name="Physical Possibility",
            rule_id="PHYS",
            priority=RulePriority.PHYSICAL_IMPOSSIBLE,
            weight=float("inf"),  # Infinite penalty - must never occur
            enabled=True,  # Always enabled, cannot be disabled
        )

    def check_sst(self, sst: SST) -> RuleResult:
        """
        Check for physical impossibilities in SST.
        
        Returns:
            RuleResult with critical violations if impossible
        """
        violations: List[RuleViolation] = []

        # Check 1: Sandwich drops
        sandwich_violations = self._check_sandwich_drops(sst)
        violations.extend(sandwich_violations)

        # Check 2: Ply count consistency
        count_violations = self._check_ply_counts(sst)
        violations.extend(count_violations)

        passed = len(violations) == 0

        return RuleResult(
            rule_name=self.name,
            passed=passed,
            violations=violations,
            score=1.0 if passed else 0.0,
            checked_items=sst.rows * sst.cols,
        )

    def _check_sandwich_drops(self, sst: SST) -> List[RuleViolation]:
        """
        Check for sandwich drops: [active, drop, active] pattern.
        
        This is physically impossible - you can't have a gap in the middle
        of continuous plies.
        """
        violations: List[RuleViolation] = []

        for ply_idx in range(sst.rows):
            row = sst.get_row(ply_idx)

            # Look for pattern: active -> drop -> active
            for i in range(len(row) - 2):
                if row[i].is_active and row[i + 1].is_dropped and row[i + 2].is_active:
                    violation = self.create_violation(
                        message=f"Physical impossibility: Ply {ply_idx} has sandwich drop at P{i+1}",
                        positions=[ply_idx],
                        panels=[i, i + 1, i + 2],
                        severity=ViolationSeverity.CRITICAL,
                        details={
                            "ply_index": ply_idx,
                            "pattern": f"[P{i}:active, P{i+1}:drop, P{i+2}:active]",
                            "explanation": "Cannot have ply drop between active plies",
                        },
                        can_repair=False,
                    )
                    violations.append(violation)

        return violations

    def _check_ply_counts(self, sst: SST) -> List[RuleViolation]:
        """
        Check that active ply counts match panel specifications.
        """
        violations: List[RuleViolation] = []

        for panel_idx in range(sst.cols):
            column = sst.get_column(panel_idx)
            active_count = sum(1 for cell in column if cell.is_active)
            expected_count = sst.panel_set[panel_idx].ply_count

            if active_count != expected_count:
                violation = self.create_violation(
                    message=f"Panel {panel_idx} ply count mismatch: {active_count} active vs {expected_count} expected",
                    positions=[],
                    panels=[panel_idx],
                    severity=ViolationSeverity.CRITICAL,
                    details={
                        "panel_index": panel_idx,
                        "active_count": active_count,
                        "expected_count": expected_count,
                    },
                    can_repair=False,
                )
                violations.append(violation)

        return violations

    @staticmethod
    def validate_user_constraints(constraints: "UserConstraints") -> List[str]:
        """
        Validate user constraints for physical impossibilities.
        
        Called BEFORE optimization to catch impossible inputs.
        
        Returns:
            List of error messages (empty if valid)
        """
        errors: List[str] = []

        # Check for sandwich locks
        for ply_idx in range(constraints.panel_set.max_plies):
            locks = constraints.get_locks_for_ply(ply_idx)
            if len(locks) >= 2:
                sorted_locks = sorted(locks, key=lambda l: l.panel_index)

                for i in range(len(sorted_locks) - 1):
                    lock1 = sorted_locks[i]
                    lock2 = sorted_locks[i + 1]

                    # Check if any panel between them would require a drop
                    for mid_panel_idx in range(lock1.panel_index + 1, lock2.panel_index):
                        mid_panel = constraints.panel_set[mid_panel_idx]

                        if ply_idx >= mid_panel.ply_count:
                            errors.append(
                                f"Physical impossibility: Ply {ply_idx} is locked in "
                                f"P{lock1.panel_index} and P{lock2.panel_index}, "
                                f"but must be dropped in P{mid_panel_idx} (only {mid_panel.ply_count} plies)"
                            )

        return errors
