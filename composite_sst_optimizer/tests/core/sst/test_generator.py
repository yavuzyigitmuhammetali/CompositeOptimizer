"""Tests for SST Generator."""
from __future__ import annotations

import pytest

from src.core.models.laminate import Laminate
from src.core.models.panel import Panel, PanelSet
from src.core.sst.generator import SSTGenerationConfig, SSTGenerationResult, SSTGenerator


class TestSSTGenerator:
    @pytest.fixture
    def panel_set(self):
        panels = [
            Panel(index=0, ply_count=20),
            Panel(index=1, ply_count=18),
            Panel(index=2, ply_count=16),
            Panel(index=3, ply_count=14),
            Panel(index=4, ply_count=12),
        ]
        return PanelSet(panels=panels)

    @pytest.fixture
    def guide_laminate(self):
        angles = [45, -45, 0, 90, 0, 45, -45, 90, 0, 90, 90, 0, 90, -45, 45, 0, 90, 0, -45, 45]
        return Laminate.from_angles(angles)

    def test_generate_sst(self, guide_laminate, panel_set):
        generator = SSTGenerator()
        result = generator.generate(guide_laminate, panel_set)

        assert isinstance(result, SSTGenerationResult)
        assert result.success
        assert result.sst is not None

    def test_sst_dimensions(self, guide_laminate, panel_set):
        generator = SSTGenerator()
        result = generator.generate(guide_laminate, panel_set)

        sst = result.sst
        assert sst.rows == 20
        assert sst.cols == 5

    def test_sst_panel_ply_counts(self, guide_laminate, panel_set):
        generator = SSTGenerator()
        result = generator.generate(guide_laminate, panel_set)

        sst = result.sst

        expected_counts = [20, 18, 16, 14, 12]
        for panel_idx, expected in enumerate(expected_counts):
            column = sst.get_column(panel_idx)
            active = sum(1 for cell in column if cell.is_active)
            assert active == expected

    def test_sst_continuity(self, guide_laminate, panel_set):
        generator = SSTGenerator()
        result = generator.generate(guide_laminate, panel_set)

        sst = result.sst

        for ply_idx in range(sst.rows):
            dropped = False
            for panel_idx in range(sst.cols):
                cell = sst.get_cell(ply_idx, panel_idx)
                if cell.is_dropped:
                    dropped = True
                elif dropped:
                    pytest.fail(f"Ply {ply_idx} reappears after drop at panel {panel_idx}")

    def test_sst_angle_consistency(self, guide_laminate, panel_set):
        generator = SSTGenerator()
        result = generator.generate(guide_laminate, panel_set)

        sst = result.sst

        for ply_idx in range(sst.rows):
            angles = set()
            for panel_idx in range(sst.cols):
                cell = sst.get_cell(ply_idx, panel_idx)
                if cell.is_active:
                    angles.add(cell.angle)

            assert len(angles) <= 1


class TestSSTGeneratorWithConstraints:
    def test_guide_too_small(self):
        guide = Laminate.from_angles([45, -45, 0, 90] * 4)
        panels = [Panel(index=0, ply_count=20)]
        panel_set = PanelSet(panels=panels)

        generator = SSTGenerator()
        result = generator.generate(guide, panel_set)

        assert not result.success
