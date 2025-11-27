"""
User constraints model for Advanced Mode.

Captures all user inputs including:
- Matrix locks (specific positions)
- Target counts (per panel per angle)
- Global settings
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set

from ..constants import Angle
from .panel import PanelConstraints, PanelSet


@dataclass
class MatrixLock:
    """
    Represents a user-locked cell in the Advanced Mode matrix.
    """

    ply_index: int
    panel_index: int
    angle: Angle

    def __hash__(self) -> int:
        return hash((self.ply_index, self.panel_index))

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, MatrixLock):
            return False
        return (self.ply_index == other.ply_index and
                self.panel_index == other.panel_index)


@dataclass
class UserConstraints:
    """
    Complete user constraints for Advanced Mode optimization.
    
    This is the primary input to the optimization algorithm.
    
    Attributes:
        panel_set: Panel configuration with ply counts
        matrix_locks: Set of user-locked cells
        panel_targets: Per-panel angle count targets
        global_settings: Global rule toggles and parameters
    """

    panel_set: PanelSet
    matrix_locks: Set[MatrixLock] = field(default_factory=set)
    panel_targets: Dict[int, Dict[Angle, int]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Initialize default targets for all panels."""
        for panel in self.panel_set:
            if panel.index not in self.panel_targets:
                self.panel_targets[panel.index] = {
                    angle: 0 for angle in Angle.all_angles()
                }

    # =========================================================================
    # MATRIX LOCKS
    # =========================================================================

    def add_lock(self, ply_index: int, panel_index: int, angle: Angle) -> None:
        """Lock a specific cell to a specific angle."""
        lock = MatrixLock(ply_index, panel_index, angle)
        self.matrix_locks.add(lock)

    def remove_lock(self, ply_index: int, panel_index: int) -> None:
        """Remove lock from a cell."""
        to_remove = None
        for lock in self.matrix_locks:
            if lock.ply_index == ply_index and lock.panel_index == panel_index:
                to_remove = lock
                break
        if to_remove:
            self.matrix_locks.remove(to_remove)

    def is_locked(self, ply_index: int, panel_index: int) -> bool:
        """Check if a cell is locked."""
        return any(
            lock.ply_index == ply_index and lock.panel_index == panel_index
            for lock in self.matrix_locks
        )

    def get_lock(self, ply_index: int, panel_index: int) -> Optional[MatrixLock]:
        """Get lock at position if exists."""
        for lock in self.matrix_locks:
            if lock.ply_index == ply_index and lock.panel_index == panel_index:
                return lock
        return None

    def get_locks_for_panel(self, panel_index: int) -> List[MatrixLock]:
        """Get all locks for a specific panel."""
        return [lock for lock in self.matrix_locks if lock.panel_index == panel_index]

    def get_locks_for_ply(self, ply_index: int) -> List[MatrixLock]:
        """Get all locks for a specific ply across panels."""
        return [lock for lock in self.matrix_locks if lock.ply_index == ply_index]

    # =========================================================================
    # PANEL TARGETS
    # =========================================================================

    def set_target(self, panel_index: int, angle: Angle, count: int) -> None:
        """Set target count for an angle in a panel (0 = free)."""
        if panel_index not in self.panel_targets:
            self.panel_targets[panel_index] = {a: 0 for a in Angle.all_angles()}
        self.panel_targets[panel_index][angle] = count

    def get_target(self, panel_index: int, angle: Angle) -> int:
        """Get target count for an angle in a panel."""
        return self.panel_targets.get(panel_index, {}).get(angle, 0)

    def has_targets_for_panel(self, panel_index: int) -> bool:
        """Check if panel has any non-zero targets."""
        targets = self.panel_targets.get(panel_index, {})
        return any(count > 0 for count in targets.values())

    # =========================================================================
    # VALIDATION
    # =========================================================================

    def validate(self) -> List[str]:
        """
        Comprehensive validation of all user constraints.
        
        Returns:
            List of error messages (empty if valid)
        """
        errors = []

        # Validate panel set
        errors.extend(self.panel_set.validate_all())

        # Validate matrix locks
        errors.extend(self._validate_matrix_locks())

        # Validate panel targets
        errors.extend(self._validate_panel_targets())

        # Validate physical constraints
        errors.extend(self._validate_physical_constraints())

        return errors

    def _validate_matrix_locks(self) -> List[str]:
        """Validate all matrix locks are within bounds and consistent."""
        errors = []
        max_plies = self.panel_set.max_plies
        panel_count = self.panel_set.panel_count

        for lock in self.matrix_locks:
            # Check bounds
            if lock.ply_index >= max_plies:
                errors.append(
                    f"Lock at ({lock.ply_index}, {lock.panel_index}): "
                    f"ply index exceeds max ({max_plies})"
                )

            if lock.panel_index >= panel_count:
                errors.append(
                    f"Lock at ({lock.ply_index}, {lock.panel_index}): "
                    f"panel index exceeds count ({panel_count})"
                )

            # Check if ply exists in this panel (not dropped)
            panel = self.panel_set[lock.panel_index]
            if lock.ply_index >= panel.ply_count:
                # This lock might be valid if it's forcing a drop
                # But the angle doesn't make sense for a dropped ply
                errors.append(
                    f"Lock at ({lock.ply_index}, P{lock.panel_index}): "
                    f"position exceeds panel ply count ({panel.ply_count})"
                )

        return errors

    def _validate_panel_targets(self) -> List[str]:
        """Validate panel targets are achievable."""
        errors = []

        for panel_idx, targets in self.panel_targets.items():
            panel = self.panel_set[panel_idx]
            total_specified = sum(targets.values())

            # Check total doesn't exceed panel ply count
            if total_specified > panel.ply_count:
                errors.append(
                    f"Panel {panel_idx}: specified plies ({total_specified}) "
                    f"exceed panel size ({panel.ply_count})"
                )

            # Check balance constraint
            plus45 = targets.get(Angle.DEG_45, 0)
            minus45 = targets.get(Angle.DEG_NEG45, 0)

            if plus45 > 0 and minus45 > 0 and plus45 != minus45:
                errors.append(
                    f"Panel {panel_idx}: unbalanced ±45° targets "
                    f"(+45°: {plus45}, -45°: {minus45})"
                )

        return errors

    def _validate_physical_constraints(self) -> List[str]:
        """Validate no physical impossibilities."""
        errors = []

        # Check for "sandwich drop" impossibility: [angle, drop, angle]
        # This is checked per ply row across panels
        for ply_idx in range(self.panel_set.max_plies):
            locks = self.get_locks_for_ply(ply_idx)
            if len(locks) >= 2:
                # Sort by panel index
                sorted_locks = sorted(locks, key=lambda l: l.panel_index)

                for i in range(len(sorted_locks) - 1):
                    lock1 = sorted_locks[i]
                    lock2 = sorted_locks[i + 1]

                    # Check panels between these locks
                    for mid_panel in range(lock1.panel_index + 1, lock2.panel_index):
                        mid_panel_obj = self.panel_set[mid_panel]

                        # If this ply should be dropped in mid_panel
                        if ply_idx >= mid_panel_obj.ply_count:
                            errors.append(
                                f"Physical impossibility: Ply {ply_idx} is locked "
                                f"in P{lock1.panel_index} and P{lock2.panel_index}, "
                                f"but must be dropped in P{mid_panel}"
                            )

        return errors

    # =========================================================================
    # CONVERSION TO PANEL CONSTRAINTS
    # =========================================================================

    def to_panel_constraints(self, panel_index: int) -> PanelConstraints:
        """Convert user constraints to PanelConstraints for a specific panel."""
        locks = self.get_locks_for_panel(panel_index)
        locked_positions = {lock.ply_index: lock.angle for lock in locks}

        return PanelConstraints(
            target_counts=self.panel_targets.get(panel_index, {}).copy(),
            locked_positions=locked_positions
        )
