"""
Ply model - represents a single layer in a composite laminate.

A ply is the fundamental building block of composite structures.
Each ply has a specific fiber orientation (angle) that determines
its mechanical properties.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..constants import Angle, CellState


@dataclass(frozen=True, slots=True)
class Ply:
    """
    Immutable representation of a single composite ply.
    
    Attributes:
        angle: Fiber orientation in degrees (0, 45, -45, or 90)
        index: Position in the laminate stack (0 = bottom/first)
        state: Whether this ply is FREE, LOCKED by user, or a DROP position
        
    Example:
        >>> ply = Ply(angle=Angle.DEG_45, index=0)
        >>> ply.angle
        <Angle.DEG_45: 45>
    """

    angle: Angle
    index: int
    state: CellState = CellState.FREE

    def __post_init__(self) -> None:
        """Validate ply parameters."""
        if self.index < 0:
            raise ValueError(f"Ply index must be non-negative, got {self.index}")

    @property
    def is_locked(self) -> bool:
        """Check if this ply position is locked by user."""
        return self.state == CellState.LOCKED

    @property
    def is_free(self) -> bool:
        """Check if algorithm can modify this ply."""
        return self.state == CellState.FREE

    @property
    def is_off_axis(self) -> bool:
        """Check if ply is off-axis (requires balance)."""
        return self.angle in Angle.off_axis_angles()

    def with_angle(self, new_angle: Angle) -> Ply:
        """Create a new Ply with different angle (immutable update)."""
        if self.is_locked:
            raise ValueError("Cannot change angle of locked ply")
        return Ply(angle=new_angle, index=self.index, state=self.state)

    def with_state(self, new_state: CellState) -> Ply:
        """Create a new Ply with different state (immutable update)."""
        return Ply(angle=self.angle, index=self.index, state=new_state)


@dataclass(frozen=True, slots=True)
class PlyDrop:
    """
    Represents a ply drop (termination) between panels.
    
    When transitioning from a thick panel to a thin panel,
    certain plies must be terminated (dropped).
    
    Attributes:
        ply_index: Index of the ply being dropped
        from_panel: Panel index where ply exists
        to_panel: Panel index where ply is dropped
        drop_rank: Order of dropping (1 = first to drop)
    """

    ply_index: int
    from_panel: int
    to_panel: int
    drop_rank: int

    def __post_init__(self) -> None:
        """Validate drop parameters."""
        if self.from_panel >= self.to_panel:
            raise ValueError(
                f"from_panel ({self.from_panel}) must be < to_panel ({self.to_panel})"
            )
        if self.drop_rank < 1:
            raise ValueError(f"drop_rank must be >= 1, got {self.drop_rank}")
