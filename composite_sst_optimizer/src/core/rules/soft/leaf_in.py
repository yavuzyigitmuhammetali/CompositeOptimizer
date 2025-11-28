"""
Leaf-In Rule - Soft Constraint (SST-level)

Prefers dropping plies from interior (near mid-plane) rather than surfaces.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from ..base import SSTRule, RuleResult, ViolationSeverity
from ...constants import RulePriority, PenaltyWeights

if TYPE_CHECKING:
    from ...models.sst import SST


class LeafInRule(SSTRule):
    """
    Prefers internal (leaf-in) ply drops over external (leaf-out).
    
    Plies should be dropped from the interior (near mid-plane),
    keeping surface plies continuous for protection.
    
    Physical basis:
    - Better damage tolerance (surfaces protected)
    - Improved impact resistance
    - Consistent surface quality
    
    Priority: SOFT_LOW
    """

    def __init__(self, surface_zone: int = 3, enabled: bool = True):
        super().__init__(
            name="Leaf-In",
            rule_id="LEAFIN",
            priority=RulePriority.SOFT_LOW,
            weight=PenaltyWeights.LEAF_IN,
            enabled=enabled,
        )
        self.surface_zone = surface_zone

    def check_sst(self, sst: SST) -> RuleResult:
        """
        Check that drops prefer interior positions.
        
        Returns:
            RuleResult with violations at surface zone drops
        """
        if not self.enabled:
            return RuleResult(rule_name=self.name, passed=True)

        violations = []
        total_drops = 0
        surface_drops = 0

        max_plies = sst.rows
        mid_plane = max_plies // 2

        for panel_idx in range(1, sst.cols):
            drops = sst.get_drops_at_transition(panel_idx - 1, panel_idx)

            for ply_idx in drops:
                total_drops += 1

                # Check if drop is in surface zone
                distance_from_surface = min(ply_idx, max_plies - 1 - ply_idx)

                if distance_from_surface < self.surface_zone:
                    surface_drops += 1

                    surface = "top" if ply_idx < mid_plane else "bottom"

                    violation = self.create_violation(
                        message=f"Ply {ply_idx} dropped near {surface} surface (prefer interior drops)",
                        positions=[ply_idx],
                        panels=[panel_idx - 1, panel_idx],
                        severity=ViolationSeverity.MINOR,
                        details={
                            "ply_index": ply_idx,
                            "surface": surface,
                            "distance_from_surface": distance_from_surface,
                            "surface_zone": self.surface_zone,
                        },
                        can_repair=True,
                    )
                    violations.append(violation)

        passed = len(violations) == 0
        score = 1.0 - (surface_drops / max(1, total_drops))

        return RuleResult(
            rule_name=self.name,
            passed=passed,
            violations=violations,
            score=max(0.0, score),
            checked_items=total_drops,
        )
