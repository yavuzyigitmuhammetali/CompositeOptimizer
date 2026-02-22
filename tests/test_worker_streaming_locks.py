from __future__ import annotations

import pytest

from sst.worker_main import _build_problem_for_streaming


pytestmark = pytest.mark.unit


def _request(mode: str) -> dict:
    return {
        "panels": [
            {"name": "P1", "count0": 1, "count90": 1, "count45": 0, "countm45": 0}
        ],
        "locks": [{"row": 0, "panel": 0, "value": "90"}],
        "rules": [],
        "drop_off": {"enabled": False},
        "solve": {
            "mode": mode,
            "deterministic": True,
            "num_search_workers": 1,
            "random_seed": 1,
        },
    }


def _assert_locked(problem) -> None:
    sol = problem.solve(time_limit_s=0.2)
    assert sol.status in {"OPTIMAL", "FEASIBLE"}
    assert sol.grid
    assert sol.grid[0][0] == "90"


def test_worker_streaming_locks_live_mode() -> None:
    problem = _build_problem_for_streaming(_request("live"))
    _assert_locked(problem)


def test_worker_streaming_locks_test_mode() -> None:
    problem = _build_problem_for_streaming(_request("test"))
    _assert_locked(problem)
