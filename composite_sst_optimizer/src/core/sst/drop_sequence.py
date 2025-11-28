"""
Ply drop sequencing algorithms.

Determines the order in which plies are dropped from thick to thin panels.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Dict, List, Optional, Set, Tuple, TYPE_CHECKING

import numpy as np

from ..constants import Angle, Defaults

if TYPE_CHECKING:
    from ..models.laminate import Laminate
    from ..models.panel import PanelSet


class DropStrategy(Enum):
    """Strategy for selecting which plies to drop."""

    LEAF_IN = auto()  # Drop from interior (near mid-plane) first
    LEAF_OUT = auto()  # Drop from exterior (near surfaces) first
    BALANCED = auto()  # Alternate between interior and exterior
    OPTIMIZED = auto()  # Use fitness-based selection


@dataclass
class DropCandidate:
    """A candidate ply for dropping."""

    ply_index: int
    distance_from_surface: int
    distance_from_midplane: int
    angle: Angle
    priority_score: float = 0.0

    @property
    def is_surface_ply(self) -> bool:
        """Check if this ply is at the surface."""
        return self.distance_from_surface == 0

    @property
    def is_near_midplane(self) -> bool:
        """Check if ply is near mid-plane."""
        return self.distance_from_midplane <= 2


@dataclass
class DropDecision:
    """Decision about which ply to drop at a transition."""

    ply_index: int
    symmetric_index: int  # Mirror ply for symmetry
    from_panel: int
    to_panel: int
    drop_rank: int  # Order in overall drop sequence

    @property
    def drops_pair(self) -> bool:
        """Check if this drops a symmetric pair."""
        return self.ply_index != self.symmetric_index


@dataclass
class DropSequence:
    """Complete sequence of ply drops for an SST."""

    decisions: List[DropDecision] = field(default_factory=list)
    total_drops: int = 0

    def add_decision(self, decision: DropDecision) -> None:
        """Record a drop decision."""
        self.decisions.append(decision)
        self.total_drops += 1
        if decision.drops_pair:
            self.total_drops += 1

    def get_drops_at_transition(self, from_panel: int, to_panel: int) -> List[DropDecision]:
        """Get all drops at a specific panel transition."""
        return [d for d in self.decisions if d.from_panel == from_panel and d.to_panel == to_panel]

    def get_dropped_plies_at_panel(self, panel_index: int) -> Set[int]:
        """Get all ply indices that are dropped at or before this panel."""
        dropped: Set[int] = set()
        for d in self.decisions:
            if d.to_panel <= panel_index:
                dropped.add(d.ply_index)
                if d.drops_pair:
                    dropped.add(d.symmetric_index)
        return dropped

    def is_ply_active_at_panel(self, ply_index: int, panel_index: int) -> bool:
        """Check if a ply is still active (not dropped) at a panel."""
        return ply_index not in self.get_dropped_plies_at_panel(panel_index)


class DropSequencer:
    """
    Determines the optimal sequence for dropping plies.
    
    Considers:
    - Covering rule (protect surface plies)
    - Symmetry (drop pairs together)
    - Staggering (distribute drops)
    - Max stopping (limit simultaneous drops)
    - Internal continuity (bridge plies)
    """

    def __init__(
        self,
        strategy: DropStrategy = DropStrategy.LEAF_IN,
        max_simultaneous_drops: int = Defaults.MAX_SIMULTANEOUS_DROPS,
        protected_surface_plies: int = 1,
        bridge_interval: int = Defaults.INTERNAL_CONTINUITY_INTERVAL,
    ):
        self.strategy = strategy
        self.max_simultaneous_drops = max_simultaneous_drops
        self.protected_surface_plies = protected_surface_plies
        self.bridge_interval = bridge_interval

    def create_drop_sequence(self, guide_laminate: "Laminate", panel_set: "PanelSet") -> DropSequence:
        """
        Create complete drop sequence for transitioning from guide to thinner panels.
        """
        sequence = DropSequence()
        n_plies = guide_laminate.ply_count
        mid_plane = n_plies // 2

        active_plies: Set[int] = set(range(n_plies))
        consecutive_drops = 0
        drop_rank = 1

        for panel_idx in range(1, panel_set.panel_count):
            consecutive_drops = 0
            prev_panel = panel_set[panel_idx - 1]
            curr_panel = panel_set[panel_idx]
            plies_to_drop = prev_panel.ply_count - curr_panel.ply_count

            if plies_to_drop <= 0:
                continue

            candidates = self._get_drop_candidates(guide_laminate, active_plies, mid_plane)
            drops_this_transition: List[DropDecision] = []

            while len(drops_this_transition) * 2 < plies_to_drop and candidates:
                if consecutive_drops >= self.bridge_interval:
                    consecutive_drops = 0
                    break

                if len(drops_this_transition) >= self.max_simultaneous_drops:
                    break

                candidate = self._select_best_candidate(candidates)

                if candidate is None:
                    break

                symmetric_idx = n_plies - 1 - candidate.ply_index

                decision = DropDecision(
                    ply_index=candidate.ply_index,
                    symmetric_index=symmetric_idx,
                    from_panel=panel_idx - 1,
                    to_panel=panel_idx,
                    drop_rank=drop_rank,
                )

                sequence.add_decision(decision)
                drops_this_transition.append(decision)

                active_plies.discard(candidate.ply_index)
                active_plies.discard(symmetric_idx)

                candidates = [c for c in candidates if c.ply_index != candidate.ply_index]

                drop_rank += 1
                consecutive_drops += 1

        return sequence

    def _get_drop_candidates(self, laminate: "Laminate", active_plies: Set[int], mid_plane: int) -> List[DropCandidate]:
        """Get valid candidates for dropping."""
        candidates: List[DropCandidate] = []
        n = laminate.ply_count

        for ply_idx in active_plies:
            if ply_idx > mid_plane:
                continue

            dist_from_top = ply_idx
            dist_from_bottom = n - 1 - ply_idx
            dist_from_surface = min(dist_from_top, dist_from_bottom)
            dist_from_mid = abs(ply_idx - mid_plane)

            if dist_from_surface < self.protected_surface_plies:
                continue

            if laminate[ply_idx].is_locked:
                continue

            candidate = DropCandidate(
                ply_index=ply_idx,
                distance_from_surface=int(dist_from_surface),
                distance_from_midplane=int(dist_from_mid),
                angle=laminate[ply_idx].angle,
            )

            candidate.priority_score = self._calculate_priority(candidate)

            candidates.append(candidate)

        return candidates

    def _calculate_priority(self, candidate: DropCandidate) -> float:
        """Calculate drop priority score (higher = drop first)."""
        score = 0.0

        if self.strategy == DropStrategy.LEAF_IN:
            score = 100 - candidate.distance_from_midplane

        elif self.strategy == DropStrategy.LEAF_OUT:
            score = float(candidate.distance_from_midplane)

        elif self.strategy == DropStrategy.BALANCED:
            score = 50 + float(np.random.uniform(-10, 10))

        elif self.strategy == DropStrategy.OPTIMIZED:
            score = (
                (100 - candidate.distance_from_midplane) * 0.4
                + candidate.distance_from_surface * 0.3
                + float(np.random.uniform(0, 20)) * 0.3
            )

        return score

    def _select_best_candidate(self, candidates: List[DropCandidate]) -> Optional[DropCandidate]:
        """Select the best candidate to drop."""
        if not candidates:
            return None

        candidates.sort(key=lambda c: c.priority_score, reverse=True)
        return candidates[0]


class AdaptiveDropSequencer(DropSequencer):
    """
    Drop sequencer that adapts based on constraint satisfaction.
    
    Uses feedback from rule violations to improve drop decisions.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.angle_drop_history: Dict[Angle, int] = {}

    def create_drop_sequence_with_feedback(
        self, guide_laminate: "Laminate", panel_set: "PanelSet", previous_violations: Optional[List[str]] = None
    ) -> DropSequence:
        """Create drop sequence considering previous violation feedback."""
        if previous_violations:
            self._adjust_for_violations(previous_violations)

        return self.create_drop_sequence(guide_laminate, panel_set)

    def _adjust_for_violations(self, violations: List[str]) -> None:
        """Adjust parameters based on violation types."""
        for violation in violations:
            v_lower = violation.lower()
            if "covering" in v_lower:
                self.protected_surface_plies += 1
            elif "max stopping" in v_lower:
                self.max_simultaneous_drops = max(1, self.max_simultaneous_drops - 1)
            elif "internal continuity" in v_lower:
                self.bridge_interval = max(1, self.bridge_interval - 1)
