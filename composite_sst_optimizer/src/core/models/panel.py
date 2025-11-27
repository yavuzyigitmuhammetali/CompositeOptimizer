"""
Panel model - represents a structural panel in the SST.

Each panel has a specific thickness (ply count) and may have
user-defined constraints on ply positions and counts.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterator, List, Optional

from ..constants import Angle
from .laminate import Laminate


@dataclass
class PanelConstraints:
    """
    User-defined constraints for a single panel.
    
    Attributes:
        target_counts: Required count for each angle (0 = algorithm decides)
        locked_positions: Dict mapping position index to required angle
    """

    target_counts: Dict[Angle, int] = field(default_factory=dict)
    locked_positions: Dict[int, Angle] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Initialize default target counts."""
        for angle in Angle.all_angles():
            if angle not in self.target_counts:
                self.target_counts[angle] = 0  # 0 = free

    @property
    def has_count_constraints(self) -> bool:
        """Check if any angle counts are specified."""
        return any(count > 0 for count in self.target_counts.values())

    @property
    def has_position_constraints(self) -> bool:
        """Check if any positions are locked."""
        return len(self.locked_positions) > 0

    @property
    def total_specified_plies(self) -> int:
        """Total plies specified by target counts."""
        return sum(self.target_counts.values())

    def get_locked_count(self, angle: Angle) -> int:
        """Count how many positions are locked to a specific angle."""
        return sum(1 for a in self.locked_positions.values() if a == angle)

    def get_free_count_needed(self, angle: Angle) -> int:
        """
        Calculate how many free (unlocked) plies of this angle are needed.
        
        = target_count - locked_count
        """
        target = self.target_counts.get(angle, 0)
        locked = self.get_locked_count(angle)
        return max(0, target - locked)


@dataclass
class Panel:
    """
    Represents a structural panel in the composite structure.
    
    A panel is characterized by its thickness (ply count) and position
    in the SST. Thicker panels have more plies; ply drops occur when
    transitioning from thick to thin panels.
    
    Attributes:
        index: Panel position (0 = thickest/root panel)
        ply_count: Number of plies in this panel
        constraints: User-defined constraints
        laminate: The actual stacking sequence (set after optimization)
    """

    index: int
    ply_count: int
    constraints: PanelConstraints = field(default_factory=PanelConstraints)
    laminate: Optional[Laminate] = None

    def __post_init__(self) -> None:
        """Validate panel parameters."""
        if self.index < 0:
            raise ValueError(f"Panel index must be non-negative, got {self.index}")
        if self.ply_count < 4:
            raise ValueError(f"Panel must have at least 4 plies, got {self.ply_count}")

    @property
    def is_root_panel(self) -> bool:
        """Check if this is the root (thickest) panel."""
        return self.index == 0

    @property
    def has_constraints(self) -> bool:
        """Check if panel has any user constraints."""
        return (
            self.constraints.has_count_constraints or
            self.constraints.has_position_constraints
        )

    def validate_constraints(self) -> List[str]:
        """
        Validate that constraints are satisfiable.
        
        Returns:
            List of validation error messages (empty if valid)
        """
        errors = []

        # Check total specified doesn't exceed ply count
        if self.constraints.total_specified_plies > self.ply_count:
            errors.append(
                f"Panel {self.index}: Specified plies ({self.constraints.total_specified_plies}) "
                f"exceed panel ply count ({self.ply_count})"
            )

        # Check locked positions are within range
        for pos in self.constraints.locked_positions:
            if pos >= self.ply_count:
                errors.append(
                    f"Panel {self.index}: Locked position {pos} exceeds "
                    f"ply count ({self.ply_count})"
                )

        # Check balance constraint is satisfiable
        plus45_target = self.constraints.target_counts.get(Angle.DEG_45, 0)
        minus45_target = self.constraints.target_counts.get(Angle.DEG_NEG45, 0)

        if plus45_target > 0 and minus45_target > 0:
            if plus45_target != minus45_target:
                errors.append(
                    f"Panel {self.index}: Unbalanced ±45° targets "
                    f"(+45°: {plus45_target}, -45°: {minus45_target})"
                )

        return errors


@dataclass
class PanelSet:
    """
    Collection of panels forming a tapered structure.
    
    Panels are ordered from thickest (index 0) to thinnest.
    Each subsequent panel must have equal or fewer plies.
    """

    panels: List[Panel] = field(default_factory=list)

    def __post_init__(self) -> None:
        """Validate panel ordering."""
        self._validate_ordering()

    def _validate_ordering(self) -> None:
        """Ensure panels are in descending ply count order."""
        for i in range(1, len(self.panels)):
            if self.panels[i].ply_count > self.panels[i - 1].ply_count:
                raise ValueError(
                    f"Panel {i} has more plies ({self.panels[i].ply_count}) "
                    f"than Panel {i-1} ({self.panels[i-1].ply_count})"
                )

    @property
    def panel_count(self) -> int:
        """Number of panels."""
        return len(self.panels)

    @property
    def max_plies(self) -> int:
        """Maximum ply count (root panel)."""
        return self.panels[0].ply_count if self.panels else 0

    @property
    def min_plies(self) -> int:
        """Minimum ply count (tip panel)."""
        return self.panels[-1].ply_count if self.panels else 0

    @property
    def total_drops(self) -> int:
        """Total number of ply drops across all transitions."""
        return self.max_plies - self.min_plies

    def get_drops_between(self, from_panel: int, to_panel: int) -> int:
        """Get number of plies dropped between two panels."""
        return self.panels[from_panel].ply_count - self.panels[to_panel].ply_count

    def get_ply_counts(self) -> List[int]:
        """Get list of ply counts for all panels."""
        return [p.ply_count for p in self.panels]

    def validate_all(self) -> List[str]:
        """Validate all panels and return any errors."""
        errors = []
        for panel in self.panels:
            errors.extend(panel.validate_constraints())
        return errors

    def __iter__(self) -> Iterator[Panel]:
        """Iterate over panels."""
        return iter(self.panels)

    def __getitem__(self, index: int) -> Panel:
        return self.panels[index]

    def __len__(self) -> int:
        return self.panel_count
