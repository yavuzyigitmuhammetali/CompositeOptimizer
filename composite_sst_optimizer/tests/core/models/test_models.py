from __future__ import annotations

import pytest
import numpy as np

from src.core.constants import Angle, CellState
from src.core.models import (
    Ply,
    Laminate,
    Panel,
    PanelSet,
    SST,
    UserConstraints,
)


def test_ply_lock_behavior() -> None:
    ply = Ply(angle=Angle.DEG_45, index=0, state=CellState.LOCKED)
    with pytest.raises(ValueError):
        ply.with_angle(Angle.DEG_NEG45)


def test_laminate_symmetry_and_balance() -> None:
    laminate = Laminate.from_angles([45, -45, -45, 45])
    assert laminate.is_symmetric()
    assert laminate.is_balanced()
    assert laminate.to_notation() == "[45/-45]s"


def test_panel_constraints_validation() -> None:
    panel = Panel(index=0, ply_count=4)
    panel.constraints.locked_positions[5] = Angle.DEG_0
    errors = panel.validate_constraints()
    assert any("Locked position 5 exceeds" in err for err in errors)


def test_sst_numpy_conversion() -> None:
    panel_set = PanelSet([Panel(index=0, ply_count=6), Panel(index=1, ply_count=4)])
    guide = Laminate.from_angles([0, 45, -45, 90, 45, -45])
    sst = SST(guide_laminate=guide, panel_set=panel_set)

    sst.set_cell(0, 0, Angle.DEG_0)
    sst.set_cell(1, 0, Angle.DEG_45)
    sst.set_cell(0, 1, Angle.DEG_0)
    sst.set_cell(1, 1, Angle.DEG_45)

    array = sst.to_numpy()
    assert array.shape == (6, 2)
    assert array[0, 0] == 0
    assert array[0, 1] == 0
    assert array[5, 1] == -999


def test_user_constraints_detects_invalid_lock() -> None:
    panel_set = PanelSet([Panel(index=0, ply_count=6), Panel(index=1, ply_count=4)])
    constraints = UserConstraints(panel_set=panel_set)
    constraints.add_lock(ply_index=5, panel_index=1, angle=Angle.DEG_0)

    validation_errors = constraints.validate()
    assert any("position exceeds panel ply count" in err for err in validation_errors)
