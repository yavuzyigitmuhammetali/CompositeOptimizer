from __future__ import annotations

import pytest

from sst.ui.panels.paint_lock_logic import (
    apply_edit_to_explicit,
    build_paint_state,
)


pytestmark = pytest.mark.unit


def _panels() -> list[dict[str, int | str]]:
    return [
        {
            "name": "P1",
            "count0": 1,
            "count90": 1,
            "count45": 1,
            "countm45": 0,
            "thickness": 3,
        },
        {
            "name": "P2",
            "count0": 1,
            "count90": 1,
            "count45": 0,
            "countm45": 0,
            "thickness": 2,
        },
    ]


def test_angle_click_applies_prefix() -> None:
    state = build_paint_state(
        [{"row": 2, "panel": 1, "value": "90"}],
        rows=4,
        panel_count=2,
        panels=_panels(),
        rules_config=[],
    )
    assert not state.errors
    assert state.derived_grid[2][0] == "90"
    assert state.derived_grid[2][1] == "90"


def test_angle_click_uses_count_sum_when_thickness_missing() -> None:
    panels = [
        {"name": "P1", "count0": 1, "count90": 1, "count45": 1, "countm45": 1},
    ]
    state = build_paint_state(
        [{"row": 0, "panel": 0, "value": "0"}],
        rows=4,
        panel_count=1,
        panels=panels,
        rules_config=[],
    )
    assert not state.errors
    assert state.derived_grid[0][0] == "0"


def test_drop_click_applies_suffix() -> None:
    state = build_paint_state(
        [{"row": 1, "panel": 0, "value": "DROP"}],
        rows=4,
        panel_count=2,
        panels=_panels(),
        rules_config=[],
    )
    assert not state.errors
    assert state.derived_grid[1][0] == "DROP"
    assert state.derived_grid[1][1] == "DROP"


def test_conflicting_angles_rejected() -> None:
    state = build_paint_state(
        [
            {"row": 0, "panel": 0, "value": "90"},
            {"row": 0, "panel": 1, "value": "0"},
        ],
        rows=4,
        panel_count=2,
        panels=_panels(),
        rules_config=[],
    )
    assert state.errors
    assert "Paint conflict" in state.errors[0]


def test_drop_and_angle_conflict_rejected() -> None:
    state = build_paint_state(
        [
            {"row": 0, "panel": 0, "value": "DROP"},
            {"row": 0, "panel": 1, "value": "90"},
        ],
        rows=4,
        panel_count=2,
        panels=_panels(),
        rules_config=[],
    )
    assert state.errors


def test_target_zero_guard_blocks_angle() -> None:
    panels = [
        {
            "name": "P1",
            "count0": 4,
            "count90": 0,
            "count45": 0,
            "countm45": 0,
            "thickness": 4,
        }
    ]
    state = build_paint_state(
        [{"row": 0, "panel": 0, "value": "90"}],
        rows=4,
        panel_count=1,
        panels=panels,
        rules_config=[],
    )
    assert state.errors
    assert "exceeds target" in " ".join(state.errors)


def test_null_erase_recomputes() -> None:
    explicit = apply_edit_to_explicit([], row=1, panel=1, value="90")
    assert explicit
    explicit = apply_edit_to_explicit(explicit, row=1, panel=1, value="NULL")
    assert explicit == []
