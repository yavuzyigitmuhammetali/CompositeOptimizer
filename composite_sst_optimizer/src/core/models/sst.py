"""
SST (Stacking Sequence Table) model.

The SST is the final output - a complete description of how plies
are arranged across all panels, including ply drop information.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple
import numpy as np

from ..constants import Angle, CellState
from .ply import Ply, PlyDrop
from .laminate import Laminate
from .panel import PanelSet


@dataclass
class SSTCell:
    """
    Single cell in the SST matrix.
    
    Represents the state of a specific ply position in a specific panel.
    """

    ply_index: int  # Row in SST
    panel_index: int  # Column in SST
    angle: Optional[Angle] = None  # None if dropped
    state: CellState = CellState.FREE

    @property
    def is_dropped(self) -> bool:
        """Check if this ply is dropped at this panel."""
        return self.angle is None or self.state == CellState.DROP

    @property
    def is_active(self) -> bool:
        """Check if ply exists (not dropped) at this panel."""
        return not self.is_dropped


@dataclass
class SST:
    """
    Stacking Sequence Table - the complete optimization result.
    
    The SST is a 2D table where:
    - Rows represent ply positions (0 to max_plies-1)
    - Columns represent panels (0 to panel_count-1)
    - Each cell contains the angle or indicates a drop
    
    Attributes:
        guide_laminate: The thickest (reference) laminate
        panel_set: The panel configuration
        matrix: 2D array of SSTCell objects
        drop_sequence: Ordered list of ply drops
        fitness: Final fitness score
        violations: List of rule violations
    """

    guide_laminate: Laminate
    panel_set: PanelSet
    matrix: List[List[SSTCell]] = field(default_factory=list)
    drop_sequence: List[PlyDrop] = field(default_factory=list)
    fitness: float = 0.0
    violations: List[str] = field(default_factory=list)
    generation_found: int = 0

    def __post_init__(self) -> None:
        """Initialize SST matrix if empty."""
        if not self.matrix:
            self._initialize_matrix()

    def _initialize_matrix(self) -> None:
        """Create initial SST matrix structure."""
        max_plies = self.panel_set.max_plies
        panel_count = self.panel_set.panel_count

        self.matrix = []
        for ply_idx in range(max_plies):
            row = []
            for panel_idx in range(panel_count):
                cell = SSTCell(
                    ply_index=ply_idx,
                    panel_index=panel_idx,
                    angle=None,
                    state=CellState.FREE
                )
                row.append(cell)
            self.matrix.append(row)

    # =========================================================================
    # PROPERTIES
    # =========================================================================

    @property
    def rows(self) -> int:
        """Number of rows (max ply count)."""
        return len(self.matrix)

    @property
    def cols(self) -> int:
        """Number of columns (panel count)."""
        return len(self.matrix[0]) if self.matrix else 0

    @property
    def shape(self) -> Tuple[int, int]:
        """Matrix shape (rows, cols)."""
        return (self.rows, self.cols)

    # =========================================================================
    # CELL ACCESS
    # =========================================================================

    def get_cell(self, ply_index: int, panel_index: int) -> SSTCell:
        """Get cell at specific position."""
        return self.matrix[ply_index][panel_index]

    def set_cell(self, ply_index: int, panel_index: int,
                 angle: Optional[Angle], state: CellState = CellState.FREE) -> None:
        """Set cell value."""
        self.matrix[ply_index][panel_index] = SSTCell(
            ply_index=ply_index,
            panel_index=panel_index,
            angle=angle,
            state=state
        )

    def get_column(self, panel_index: int) -> List[SSTCell]:
        """Get all cells for a specific panel."""
        return [row[panel_index] for row in self.matrix]

    def get_row(self, ply_index: int) -> List[SSTCell]:
        """Get all cells for a specific ply across all panels."""
        return self.matrix[ply_index]

    # =========================================================================
    # LAMINATE EXTRACTION
    # =========================================================================

    def get_panel_laminate(self, panel_index: int) -> Laminate:
        """
        Extract laminate for a specific panel.
        
        Only includes active (non-dropped) plies.
        """
        plies = []
        for cell in self.get_column(panel_index):
            if cell.is_active:
                plies.append(Ply(
                    angle=cell.angle,
                    index=len(plies),
                    state=cell.state
                ))
        return Laminate(plies)

    def get_all_laminates(self) -> Dict[int, Laminate]:
        """Get laminates for all panels."""
        return {
            panel_idx: self.get_panel_laminate(panel_idx)
            for panel_idx in range(self.cols)
        }

    # =========================================================================
    # DROP ANALYSIS
    # =========================================================================

    def get_drops_at_transition(self, from_panel: int, to_panel: int) -> List[int]:
        """Get ply indices that are dropped between two adjacent panels."""
        drops = []
        for ply_idx in range(self.rows):
            from_cell = self.get_cell(ply_idx, from_panel)
            to_cell = self.get_cell(ply_idx, to_panel)

            if from_cell.is_active and to_cell.is_dropped:
                drops.append(ply_idx)

        return drops

    def count_simultaneous_drops(self, from_panel: int, to_panel: int) -> int:
        """Count how many plies are dropped at a single transition."""
        return len(self.get_drops_at_transition(from_panel, to_panel))

    # =========================================================================
    # VALIDATION
    # =========================================================================

    def validate_continuity(self) -> List[str]:
        """
        Validate that plies maintain continuity across panels.
        
        Rule: If a ply exists in panel N, it must exist in all panels < N.
        """
        errors = []

        for ply_idx in range(self.rows):
            row = self.get_row(ply_idx)

            # Find first dropped panel
            first_drop = None
            for panel_idx, cell in enumerate(row):
                if cell.is_dropped and first_drop is None:
                    first_drop = panel_idx
                elif cell.is_active and first_drop is not None:
                    errors.append(
                        f"Ply {ply_idx}: Discontinuity - active at panel {panel_idx} "
                        f"but dropped at panel {first_drop}"
                    )

        return errors

    def validate_angles_preserved(self) -> List[str]:
        """
        Validate that ply angles are consistent across panels.
        
        Rule: A ply must have the same angle in all panels where it exists.
        """
        errors = []

        for ply_idx in range(self.rows):
            row = self.get_row(ply_idx)
            angles_found = set()

            for cell in row:
                if cell.is_active:
                    angles_found.add(cell.angle)

            if len(angles_found) > 1:
                errors.append(
                    f"Ply {ply_idx}: Inconsistent angles across panels - {angles_found}"
                )

        return errors

    # =========================================================================
    # NUMPY CONVERSION (for fast computation)
    # =========================================================================

    def to_numpy(self) -> np.ndarray:
        """
        Convert SST to numpy array.
        
        Values:
        - Angle value (0, 45, -45, 90) for active plies
        - -999 for dropped plies
        """
        DROP_VALUE = -999

        arr = np.full((self.rows, self.cols), DROP_VALUE, dtype=np.int16)

        for i, row in enumerate(self.matrix):
            for j, cell in enumerate(row):
                if cell.is_active:
                    arr[i, j] = cell.angle.value

        return arr

    # =========================================================================
    # DISPLAY
    # =========================================================================

    def to_string(self) -> str:
        """Create string representation of SST for display."""
        lines = []

        # Header
        header = "Ply\\Panel | " + " | ".join(f"P{i}" for i in range(self.cols))
        lines.append(header)
        lines.append("-" * len(header))

        # Rows
        for ply_idx in range(self.rows):
            row_str = f"  {ply_idx:3d}    | "
            cells = []
            for cell in self.matrix[ply_idx]:
                if cell.is_dropped:
                    cells.append(" -- ")
                else:
                    cells.append(f"{cell.angle.value:+3d}")
            row_str += " | ".join(cells)
            lines.append(row_str)

        return "\n".join(lines)

    def __repr__(self) -> str:
        return f"SST(shape={self.shape}, fitness={self.fitness:.2f})"
