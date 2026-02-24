from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from sst.ui.test_pipeline.controller import TestPipelineController
from sst.ui.test_pipeline.types import TestStepId


def _request_payload():
    return {
        "panels": [],
        "locks": [],
        "rules": [],
        "drop_off": {},
        "solve": {"mode": "test", "top_n": 10, "random_seed": 1},
        "artifacts": {},
    }


def test_run_all_plans_soft_weight_advisor_after_feasible_probe():
    controller = TestPipelineController()
    controller.set_request(_request_payload())
    with controller._lock:
        controller._run_all_active = True
        controller._run_all_waiting_step = TestStepId.FEASIBILITY_PROBE
        controller._run_all_queue = []
        controller._first_solution_seconds = 2.4

    controller._plan_run_all_after_feasibility_probe()

    with controller._lock:
        assert controller._run_all_queue == [TestStepId.WEIGHT_ADVISOR]


def test_run_all_plans_infeasibility_analysis_when_probe_finds_no_solution():
    controller = TestPipelineController()
    controller.set_request(_request_payload())
    with controller._lock:
        controller._run_all_active = True
        controller._run_all_waiting_step = TestStepId.FEASIBILITY_PROBE
        controller._run_all_queue = []
        controller._first_solution_seconds = None

    controller._plan_run_all_after_feasibility_probe()

    with controller._lock:
        assert controller._run_all_queue == [TestStepId.INFEASIBILITY_ANALYSIS]
