import pytest

from sst.rules.balance import BalanceRule
from sst.rules.orientation_percentage import OrientationPercentageRule
from sst.worker_main import _build_problem_for_streaming


pytestmark = pytest.mark.unit


def _request(mode: str):
    return {
        "panels": [
            {"name": "P1", "count0": 4, "count90": 4, "count45": 2, "countm45": 2},
        ],
        "locks": [],
        "rules": [
            {"name": "Balance", "enabled": True, "mode": "HARD"},
            {
                "name": "OrientationPercentage",
                "enabled": True,
                "mode": "HARD",
                "params": {"min_pct": 0.08, "max_pct": 0.67},
            },
        ],
        "drop_off": {"enabled": False},
        "solve": {"mode": mode, "num_search_workers": 1, "random_seed": 3},
        "artifacts": {},
    }


def test_worker_streaming_builder_strips_validation_rules_in_normal_modes():
    problem = _build_problem_for_streaming(_request("test"))

    assert not any(isinstance(rule, BalanceRule) for rule in problem.rules)
    assert not any(
        isinstance(rule, OrientationPercentageRule) for rule in problem.rules
    )


def test_worker_streaming_builder_keeps_validation_rules_in_layout_advisor_mode():
    problem = _build_problem_for_streaming(_request("layout_advisor"))

    assert any(isinstance(rule, BalanceRule) for rule in problem.rules)
    assert any(isinstance(rule, OrientationPercentageRule) for rule in problem.rules)
