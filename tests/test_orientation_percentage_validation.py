import pytest

from sst.validation.orientation_percentage import evaluate_orientation_percentage_panels


pytestmark = pytest.mark.unit


def test_orientation_percentage_boundaries_pass():
    panels = [
        {"name": "P1", "count0": 8, "count90": 25, "count45": 33, "countm45": 34},
    ]
    bounds, results = evaluate_orientation_percentage_panels(
        panels, {"min_pct": 0.08, "max_pct": 0.67}
    )
    assert bounds.min_display() == 8
    assert bounds.max_display() == 67
    assert results[0].ok
    assert results[0].group_status["0"] == "OK"
    assert results[0].group_status["+/-45"] == "OK"
    assert results[0].group_status["90"] == "OK"


def test_orientation_percentage_under_min_fails():
    panels = [
        {"name": "P1", "count0": 7, "count90": 26, "count45": 33, "countm45": 34},
    ]
    _, results = evaluate_orientation_percentage_panels(
        panels, {"min_pct": 0.08, "max_pct": 0.67}
    )
    assert not results[0].ok
    assert results[0].group_status["0"] == "LOW"


def test_orientation_percentage_over_max_fails():
    panels = [
        {"name": "P1", "count0": 8, "count90": 24, "count45": 34, "countm45": 34},
    ]
    _, results = evaluate_orientation_percentage_panels(
        panels, {"min_pct": 0.08, "max_pct": 0.67}
    )
    assert not results[0].ok
    assert results[0].group_status["+/-45"] == "HIGH"


def test_orientation_percentage_special_max80():
    panels = [
        {"name": "P1", "count0": 2, "count90": 2, "count45": 8, "countm45": 8},
    ]
    _, results_default = evaluate_orientation_percentage_panels(
        panels, {"min_pct": 0.08, "max_pct": 0.67}
    )
    assert not results_default[0].ok

    bounds, results_special = evaluate_orientation_percentage_panels(
        panels, {"allow_special_max80": True}
    )
    assert bounds.max_display() == 80
    assert results_special[0].ok
