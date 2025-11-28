from __future__ import annotations

from src.core.models.laminate import Laminate
from src.core.models.panel import Panel, PanelSet
from src.core.sst.builder import IncrementalSSTBuilder, SSTBuilder
from src.core.sst.drop_sequence import DropDecision, DropSequence


def test_sst_builder_basic() -> None:
    guide = Laminate.from_angles([45, -45, 0, 90, 0, 90])
    panels = [Panel(index=0, ply_count=6), Panel(index=1, ply_count=4)]
    panel_set = PanelSet(panels=panels)

    drop_seq = DropSequence()
    drop_seq.add_decision(DropDecision(ply_index=2, symmetric_index=1, from_panel=0, to_panel=1, drop_rank=1))

    builder = SSTBuilder()
    sst = builder.build(guide, panel_set, drop_seq)

    assert sst.rows == 6
    assert sst.cols == 2
    assert sst.get_cell(2, 1).is_dropped


def test_incremental_builder_drop() -> None:
    guide = Laminate.from_angles([45, -45, 0, 90, 0, 90])
    panels = [Panel(index=0, ply_count=6), Panel(index=1, ply_count=6)]
    panel_set = PanelSet(panels=panels)

    inc_builder = IncrementalSSTBuilder(panel_set)
    sst = inc_builder.initialize(guide)
    assert inc_builder.validate_panel_counts()

    inc_builder.drop_ply(3, at_panel=1)
    assert sst.get_cell(3, 1).is_dropped
    assert inc_builder.get_active_ply_count(1) == 5
    assert not inc_builder.validate_panel_counts()
