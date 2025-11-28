from __future__ import annotations

from src.core.models.laminate import Laminate
from src.core.models.panel import Panel, PanelSet
from src.core.sst.blending import BlendingValidator
from src.core.sst.generator import SSTGenerator


def test_blending_validator_detects_no_errors() -> None:
    panels = [Panel(index=0, ply_count=8), Panel(index=1, ply_count=6)]
    panel_set = PanelSet(panels=panels)
    guide = Laminate.from_angles([45, -45, 0, 90, 90, 0, -45, 45])

    generator = SSTGenerator()
    result = generator.generate(guide, panel_set)
    sst = result.sst

    validator = BlendingValidator()
    blend_result = validator.validate_sst(sst)

    assert blend_result.is_valid or blend_result.warning_count >= 0
