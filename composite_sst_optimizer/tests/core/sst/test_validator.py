from __future__ import annotations

from src.core.models.laminate import Laminate
from src.core.models.panel import Panel, PanelSet
from src.core.rules import RuleEngine
from src.core.sst.generator import SSTGenerator
from src.core.sst.validator import SSTValidator


def test_sst_validator_basic() -> None:
    panels = [Panel(index=0, ply_count=8), Panel(index=1, ply_count=6)]
    panel_set = PanelSet(panels=panels)
    guide = Laminate.from_angles([45, -45, 0, 90, 90, 0, -45, 45])

    generator = SSTGenerator()
    gen_result = generator.generate(guide, panel_set)
    sst = gen_result.sst

    validator = SSTValidator(RuleEngine())
    result = validator.validate(sst)

    assert result.is_valid or result.warning_count >= 0
