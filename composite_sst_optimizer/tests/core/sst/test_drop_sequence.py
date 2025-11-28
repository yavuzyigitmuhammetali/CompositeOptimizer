"""Tests for drop sequencing."""
from __future__ import annotations

import pytest

from src.core.models.laminate import Laminate
from src.core.models.panel import Panel, PanelSet
from src.core.sst.drop_sequence import DropCandidate, DropDecision, DropSequence, DropSequencer, DropStrategy


class TestDropSequencer:
    @pytest.fixture
    def simple_laminate(self):
        """Create 16-ply symmetric balanced laminate."""
        angles = [45, -45, 0, 90, 90, 0, -45, 45, 45, -45, 0, 90, 90, 0, -45, 45]
        return Laminate.from_angles(angles)

    @pytest.fixture
    def simple_panel_set(self):
        """Create panel set: 16 -> 14 -> 12 -> 10."""
        panels = [
            Panel(index=0, ply_count=16),
            Panel(index=1, ply_count=14),
            Panel(index=2, ply_count=12),
            Panel(index=3, ply_count=10),
        ]
        return PanelSet(panels=panels)

    def test_create_drop_sequence(self, simple_laminate, simple_panel_set):
        sequencer = DropSequencer(strategy=DropStrategy.LEAF_IN)
        sequence = sequencer.create_drop_sequence(simple_laminate, simple_panel_set)

        assert isinstance(sequence, DropSequence)
        assert sequence.total_drops > 0

    def test_drop_sequence_respects_symmetry(self, simple_laminate, simple_panel_set):
        sequencer = DropSequencer()
        sequence = sequencer.create_drop_sequence(simple_laminate, simple_panel_set)

        for decision in sequence.decisions:
            if decision.ply_index != decision.symmetric_index:
                assert decision.symmetric_index == 16 - 1 - decision.ply_index

    def test_leaf_in_prefers_interior(self, simple_laminate, simple_panel_set):
        sequencer = DropSequencer(strategy=DropStrategy.LEAF_IN)
        sequence = sequencer.create_drop_sequence(simple_laminate, simple_panel_set)

        if sequence.decisions:
            first_drop = sequence.decisions[0]
            mid = simple_laminate.ply_count // 2
            dist_to_mid = abs(first_drop.ply_index - mid)
            dist_to_surface = min(first_drop.ply_index, simple_laminate.ply_count - 1 - first_drop.ply_index)
            assert dist_to_mid <= dist_to_surface

    def test_protected_surface_plies(self, simple_laminate, simple_panel_set):
        sequencer = DropSequencer(protected_surface_plies=2)
        sequence = sequencer.create_drop_sequence(simple_laminate, simple_panel_set)

        for decision in sequence.decisions:
            assert decision.ply_index >= 2
            assert decision.ply_index <= 13

    def test_max_simultaneous_drops(self, simple_laminate, simple_panel_set):
        sequencer = DropSequencer(max_simultaneous_drops=1)
        sequence = sequencer.create_drop_sequence(simple_laminate, simple_panel_set)

        for from_panel in range(simple_panel_set.panel_count - 1):
            to_panel = from_panel + 1
            drops = sequence.get_drops_at_transition(from_panel, to_panel)
            assert len(drops) <= 1


class TestDropSequence:
    def test_is_ply_active(self):
        sequence = DropSequence()

        sequence.add_decision(
            DropDecision(
                ply_index=5,
                symmetric_index=10,
                from_panel=0,
                to_panel=1,
                drop_rank=1,
            )
        )

        assert sequence.is_ply_active_at_panel(5, 0)
        assert not sequence.is_ply_active_at_panel(5, 1)
        assert not sequence.is_ply_active_at_panel(5, 2)

        assert sequence.is_ply_active_at_panel(10, 0)
        assert not sequence.is_ply_active_at_panel(10, 1)
