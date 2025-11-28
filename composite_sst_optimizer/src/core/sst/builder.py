"""
SST construction and manipulation.

Builds complete SST from guide laminate and drop sequence.
"""
from __future__ import annotations

from typing import List, Optional, TYPE_CHECKING

from ..constants import CellState
from ..models.ply import PlyDrop
from ..models.sst import SST

if TYPE_CHECKING:
    from ..models.laminate import Laminate
    from ..models.panel import PanelSet
    from .drop_sequence import DropSequence


class SSTBuilder:
    """
    Builds SST from components.
    
    Takes a guide laminate and drop sequence to create complete SST.
    """

    def build(self, guide_laminate: "Laminate", panel_set: "PanelSet", drop_sequence: "DropSequence") -> SST:
        """Build complete SST from guide laminate and drop sequence."""
        sst = SST(guide_laminate=guide_laminate, panel_set=panel_set)

        self._initialize_matrix(sst, guide_laminate)
        self._apply_drops(sst, drop_sequence)
        sst.drop_sequence = self._create_ply_drops(drop_sequence)

        return sst

    def _initialize_matrix(self, sst: SST, guide_laminate: "Laminate") -> None:
        """Initialize SST matrix with guide laminate values."""
        for ply_idx in range(sst.rows):
            for panel_idx in range(sst.cols):
                angle = guide_laminate[ply_idx].angle if ply_idx < guide_laminate.ply_count else None
                state = guide_laminate[ply_idx].state if ply_idx < guide_laminate.ply_count else CellState.FREE
                sst.set_cell(ply_idx, panel_idx, angle, state)

    def _apply_drops(self, sst: SST, drop_sequence: "DropSequence") -> None:
        """Apply drop sequence to SST matrix."""
        for decision in drop_sequence.decisions:
            for panel_idx in range(decision.to_panel, sst.cols):
                sst.set_cell(decision.ply_index, panel_idx, None, CellState.DROP)

                if decision.drops_pair:
                    sst.set_cell(decision.symmetric_index, panel_idx, None, CellState.DROP)

    def _create_ply_drops(self, drop_sequence: "DropSequence") -> List[PlyDrop]:
        """Convert drop decisions to PlyDrop objects."""
        ply_drops: List[PlyDrop] = []

        for decision in drop_sequence.decisions:
            ply_drops.append(
                PlyDrop(
                    ply_index=decision.ply_index,
                    from_panel=decision.from_panel,
                    to_panel=decision.to_panel,
                    drop_rank=decision.drop_rank,
                )
            )

            if decision.drops_pair:
                ply_drops.append(
                    PlyDrop(
                        ply_index=decision.symmetric_index,
                        from_panel=decision.from_panel,
                        to_panel=decision.to_panel,
                        drop_rank=decision.drop_rank,
                    )
                )

        return ply_drops

    def build_from_chromosome(self, chromosome, panel_set: "PanelSet", drop_sequencer) -> SST:
        """Build SST from GA chromosome."""
        guide_laminate = chromosome.to_laminate()
        drop_sequence = drop_sequencer.create_drop_sequence(guide_laminate, panel_set)
        return self.build(guide_laminate, panel_set, drop_sequence)


class IncrementalSSTBuilder:
    """
    Builds SST incrementally, allowing modifications.
    """

    def __init__(self, panel_set: "PanelSet"):
        self.panel_set = panel_set
        self.sst: Optional[SST] = None

    def initialize(self, guide_laminate: "Laminate") -> SST:
        """Initialize SST with guide laminate."""
        self.sst = SST(guide_laminate=guide_laminate, panel_set=self.panel_set)

        for ply_idx, ply in enumerate(guide_laminate.plies):
            self.sst.set_cell(ply_idx, 0, ply.angle, ply.state)

            for panel_idx in range(1, self.panel_set.panel_count):
                self.sst.set_cell(ply_idx, panel_idx, ply.angle, ply.state)

        return self.sst

    def drop_ply(self, ply_index: int, at_panel: int) -> bool:
        """Drop a specific ply at a panel transition."""
        if self.sst is None:
            return False

        if at_panel < 1 or at_panel >= self.sst.cols:
            return False

        if ply_index < 0 or ply_index >= self.sst.rows:
            return False

        if not self.sst.get_cell(ply_index, at_panel - 1).is_active:
            return False

        for panel_idx in range(at_panel, self.sst.cols):
            self.sst.set_cell(ply_index, panel_idx, None, CellState.DROP)

        return True

    def drop_symmetric_pair(self, ply_index: int, at_panel: int) -> bool:
        """Drop ply and its symmetric counterpart."""
        if self.sst is None:
            return False

        symmetric_idx = self.sst.rows - 1 - ply_index

        success1 = self.drop_ply(ply_index, at_panel)
        success2 = self.drop_ply(symmetric_idx, at_panel)

        return success1 and success2

    def get_active_ply_count(self, panel_index: int) -> int:
        """Get number of active plies at a panel."""
        if self.sst is None:
            return 0

        column = self.sst.get_column(panel_index)
        return sum(1 for cell in column if cell.is_active)

    def validate_panel_counts(self) -> bool:
        """Check if active ply counts match panel specifications."""
        if self.sst is None:
            return False

        for panel_idx, panel in enumerate(self.panel_set):
            active = self.get_active_ply_count(panel_idx)
            if active != panel.ply_count:
                return False

        return True
