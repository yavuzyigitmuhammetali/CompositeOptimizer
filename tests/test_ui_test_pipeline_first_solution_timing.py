from __future__ import annotations

import os

import pytest


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")


def test_test_pipeline_first_solution_timing_uses_found_elapsed_ms():
    from sst.ui.test_pipeline.controller import TestPipelineController
    from sst.ui.test_pipeline.types import StepStatus, TestStepId

    controller = TestPipelineController()
    controller.set_request(
        {
            "panels": [],
            "locks": [],
            "rules": [],
            "drop_off": {},
            "solve": {"mode": "test", "top_n": 10, "random_seed": 1},
            "artifacts": {},
        }
    )

    timings = []
    results = []

    controller.first_solution_time_changed.connect(
        lambda value: timings.append(float(value))
    )
    controller.step_result.connect(lambda result: results.append(result))

    controller._current_job_id = "job-1"
    controller._handle_worker_message(
        {
            "type": "SOLUTION",
            "job_id": "job-1",
            "payload": {
                "found_elapsed_ms": 2840,
                "rule_report": {"RuleA": {"penalty": 11, "count": 2}},
            },
        }
    )
    controller._handle_worker_message(
        {
            "type": "SOLUTION",
            "job_id": "job-1",
            "payload": {"found_elapsed_ms": 3120},
        }
    )

    assert timings == [2.84]

    probe_success = [
        result
        for result in results
        if result.step_id == TestStepId.FEASIBILITY_PROBE
        and result.status == StepStatus.SUCCESS
    ]
    assert probe_success
    assert "2.840s" in probe_success[0].summary
