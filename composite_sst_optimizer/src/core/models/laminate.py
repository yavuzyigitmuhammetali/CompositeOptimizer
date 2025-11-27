"""
Laminate model - represents a stack of plies forming a single panel.

A laminate is defined by its stacking sequence - the ordered arrangement
of plies from bottom to top. The sequence determines the mechanical
properties of the composite panel.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Tuple, Dict, Iterator, Optional
import numpy as np

from ..constants import Angle, CellState
from .ply import Ply


@dataclass
class Laminate:
    """
    Represents a composite laminate (stack of plies).
    
    The laminate maintains its stacking sequence and provides methods
    for querying and validating the arrangement.
    
    Attributes:
        plies: Ordered list of plies (index 0 = surface/first ply)
        
    Example:
        >>> plies = [Ply(Angle.DEG_45, 0), Ply(Angle.DEG_NEG45, 1), ...]
        >>> laminate = Laminate(plies)
        >>> laminate.ply_count
        2
    """

    plies: List[Ply] = field(default_factory=list)

    def __post_init__(self) -> None:
        """Validate and reindex plies."""
        # Ensure plies have correct indices
        self.plies = [
            Ply(angle=p.angle, index=i, state=p.state)
            for i, p in enumerate(self.plies)
        ]

    # =========================================================================
    # PROPERTIES
    # =========================================================================

    @property
    def ply_count(self) -> int:
        """Total number of plies in the laminate."""
        return len(self.plies)

    @property
    def is_empty(self) -> bool:
        """Check if laminate has no plies."""
        return len(self.plies) == 0

    @property
    def angles(self) -> Tuple[Angle, ...]:
        """Get stacking sequence as tuple of angles."""
        return tuple(p.angle for p in self.plies)

    @property
    def angles_array(self) -> np.ndarray:
        """Get stacking sequence as numpy array (for fast computation)."""
        return np.array([p.angle.value for p in self.plies], dtype=np.int8)

    @property
    def mid_plane_index(self) -> float:
        """
        Get the mid-plane position.
        
        For even ply count: between two middle plies (e.g., 9.5 for 20 plies)
        For odd ply count: at center ply (e.g., 10 for 21 plies)
        """
        return (self.ply_count - 1) / 2

    @property
    def is_odd_ply_count(self) -> bool:
        """Check if laminate has odd number of plies."""
        return self.ply_count % 2 == 1

    # =========================================================================
    # ANGLE COUNTING
    # =========================================================================

    def count_angle(self, angle: Angle) -> int:
        """Count occurrences of a specific angle."""
        return sum(1 for p in self.plies if p.angle == angle)

    def get_angle_counts(self) -> Dict[Angle, int]:
        """Get count of each angle in the laminate."""
        counts = {angle: 0 for angle in Angle.all_angles()}
        for ply in self.plies:
            counts[ply.angle] += 1
        return counts

    def get_angle_percentages(self) -> Dict[Angle, float]:
        """Get percentage of each angle in the laminate."""
        if self.ply_count == 0:
            return {angle: 0.0 for angle in Angle.all_angles()}

        counts = self.get_angle_counts()
        return {
            angle: count / self.ply_count
            for angle, count in counts.items()
        }

    # =========================================================================
    # SYMMETRY OPERATIONS
    # =========================================================================

    def is_symmetric(self) -> bool:
        """
        Check if laminate is symmetric about mid-plane.
        
        For symmetric laminates: ply[i] == ply[n-1-i] for all i
        """
        n = self.ply_count
        for i in range(n // 2):
            if self.plies[i].angle != self.plies[n - 1 - i].angle:
                return False
        return True

    def get_half_laminate(self) -> List[Ply]:
        """
        Get first half of laminate (for symmetric encoding).
        
        For odd ply count, includes center ply.
        """
        half = (self.ply_count + 1) // 2
        return self.plies[:half]

    def mirror_from_half(self) -> Laminate:
        """
        Create full symmetric laminate from first half.
        
        Used to enforce symmetry after crossover/mutation.
        """
        half = self.get_half_laminate()
        n = self.ply_count

        full_plies = []
        for i, ply in enumerate(half):
            full_plies.append(ply)

        # Mirror (skip center ply for odd count)
        start = len(half) - 1 if self.is_odd_ply_count else len(half)
        for i in range(start - 1, -1, -1):
            mirror_index = n - 1 - i
            full_plies.append(Ply(
                angle=half[i].angle,
                index=mirror_index,
                state=half[i].state
            ))

        return Laminate(full_plies)

    # =========================================================================
    # BALANCE OPERATIONS
    # =========================================================================

    def is_balanced(self) -> bool:
        """
        Check if laminate is balanced (+45 count == -45 count).
        
        Balance ensures A16 = A26 = 0 (no extension-shear coupling).
        """
        return self.count_angle(Angle.DEG_45) == self.count_angle(Angle.DEG_NEG45)

    def get_balance_deficit(self) -> int:
        """
        Get the imbalance between +45 and -45 plies.
        
        Returns:
            Positive: More +45 than -45
            Negative: More -45 than +45
            Zero: Balanced
        """
        return self.count_angle(Angle.DEG_45) - self.count_angle(Angle.DEG_NEG45)

    # =========================================================================
    # SEQUENCE QUERIES
    # =========================================================================

    def get_consecutive_runs(self) -> List[Tuple[Angle, int, int]]:
        """
        Find all consecutive runs of same angle.
        
        Returns:
            List of (angle, start_index, length) tuples
        """
        if self.is_empty:
            return []

        runs = []
        current_angle = self.plies[0].angle
        start_index = 0
        length = 1

        for i, ply in enumerate(self.plies[1:], 1):
            if ply.angle == current_angle:
                length += 1
            else:
                runs.append((current_angle, start_index, length))
                current_angle = ply.angle
                start_index = i
                length = 1

        runs.append((current_angle, start_index, length))
        return runs

    def get_max_consecutive(self) -> int:
        """Get maximum consecutive plies of same angle."""
        runs = self.get_consecutive_runs()
        return max((length for _, _, length in runs), default=0)

    def get_angle_changes(self) -> List[Tuple[int, int]]:
        """
        Get angle differences between adjacent plies.
        
        Returns:
            List of (index, angle_difference) tuples
        """
        changes = []
        for i in range(1, self.ply_count):
            prev_angle = self.plies[i - 1].angle.value
            curr_angle = self.plies[i].angle.value

            # Calculate minimum angle difference (considering wrap-around)
            diff = abs(curr_angle - prev_angle)
            diff = min(diff, 180 - diff)

            changes.append((i, diff))

        return changes

    def get_max_angle_change(self) -> int:
        """Get maximum angle change between adjacent plies."""
        changes = self.get_angle_changes()
        return max((diff for _, diff in changes), default=0)

    # =========================================================================
    # LOCKED PLY OPERATIONS
    # =========================================================================

    def get_locked_indices(self) -> List[int]:
        """Get indices of all locked plies."""
        return [p.index for p in self.plies if p.is_locked]

    def get_free_indices(self) -> List[int]:
        """Get indices of all free (modifiable) plies."""
        return [p.index for p in self.plies if p.is_free]

    def count_locked(self) -> int:
        """Count number of locked plies."""
        return sum(1 for p in self.plies if p.is_locked)

    # =========================================================================
    # SURFACE PLY QUERIES
    # =========================================================================

    @property
    def top_surface_angle(self) -> Optional[Angle]:
        """Get angle of top surface ply (first ply)."""
        return self.plies[0].angle if not self.is_empty else None

    @property
    def bottom_surface_angle(self) -> Optional[Angle]:
        """Get angle of bottom surface ply (last ply)."""
        return self.plies[-1].angle if not self.is_empty else None

    def has_zero_on_surface(self) -> bool:
        """Check if 0° ply is on either surface (damage tolerance violation)."""
        if self.is_empty:
            return False
        return (
            self.plies[0].angle == Angle.DEG_0 or
            self.plies[-1].angle == Angle.DEG_0
        )

    # =========================================================================
    # COPY AND MODIFICATION
    # =========================================================================

    def copy(self) -> Laminate:
        """Create a deep copy of the laminate."""
        return Laminate([
            Ply(angle=p.angle, index=p.index, state=p.state)
            for p in self.plies
        ])

    def with_ply_at(self, index: int, angle: Angle) -> Laminate:
        """Create new laminate with modified ply at index."""
        if index < 0 or index >= self.ply_count:
            raise IndexError(f"Ply index {index} out of range [0, {self.ply_count})")

        if self.plies[index].is_locked:
            raise ValueError(f"Cannot modify locked ply at index {index}")

        new_plies = self.plies.copy()
        new_plies[index] = new_plies[index].with_angle(angle)
        return Laminate(new_plies)

    def swap_plies(self, i: int, j: int) -> Laminate:
        """Create new laminate with two plies swapped."""
        if self.plies[i].is_locked or self.plies[j].is_locked:
            raise ValueError("Cannot swap locked plies")

        new_plies = self.plies.copy()
        # Swap angles, keep indices
        angle_i, angle_j = new_plies[i].angle, new_plies[j].angle
        new_plies[i] = new_plies[i].with_angle(angle_j)
        new_plies[j] = new_plies[j].with_angle(angle_i)
        return Laminate(new_plies)

    # =========================================================================
    # NOTATION
    # =========================================================================

    def to_notation(self) -> str:
        """
        Convert to standard laminate notation.
        
        Example: [45/-45/0/90]s for symmetric
                 [45/-45/0/90]T for non-symmetric (total)
        """
        if self.is_empty:
            return "[]"

        angle_strs = []
        for ply in self.plies:
            angle_strs.append(str(ply.angle.value))

        base = "/".join(angle_strs)

        if self.is_symmetric():
            half_len = (self.ply_count + 1) // 2
            half_strs = angle_strs[:half_len]
            base = "/".join(half_strs)
            suffix = "s"
        else:
            suffix = "T"

        return f"[{base}]{suffix}"

    @classmethod
    def from_angles(cls, angles: List[int],
                    locked_indices: Optional[List[int]] = None) -> Laminate:
        """
        Create laminate from list of angle values.
        
        Args:
            angles: List of angle values (0, 45, -45, 90)
            locked_indices: Indices to mark as locked
            
        Example:
            >>> Laminate.from_angles([45, -45, 0, 90])
        """
        locked = set(locked_indices or [])
        plies = []

        for i, angle_val in enumerate(angles):
            angle = Angle(angle_val)
            state = CellState.LOCKED if i in locked else CellState.FREE
            plies.append(Ply(angle=angle, index=i, state=state))

        return cls(plies)

    # =========================================================================
    # ITERATION
    # =========================================================================

    def __iter__(self) -> Iterator[Ply]:
        """Iterate over plies."""
        return iter(self.plies)

    def __getitem__(self, index: int) -> Ply:
        """Get ply at index."""
        return self.plies[index]

    def __len__(self) -> int:
        """Get ply count."""
        return self.ply_count

    def __repr__(self) -> str:
        """String representation."""
        return f"Laminate({self.to_notation()}, n={self.ply_count})"
