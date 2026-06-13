from __future__ import annotations

from sst.ipc_validation import validate_run_event, validate_worker_message


def test_validate_run_event_rejects_unknown_type():
    ok, err = validate_run_event({"type": "NOPE", "payload": {}})
    assert not ok
    assert "unknown event type" in err


def test_validate_run_event_requires_payload_fields():
    ok, err = validate_run_event({"type": "TEST_RUN_STARTED", "payload": {"run_id": 1}})
    assert not ok
    assert (
        "payload.seed" in err
        or "payload.top_n" in err
        or "payload.start_time_ms" in err
    )


def test_validate_worker_message_accepts_solution():
    ok, err = validate_worker_message(
        {"type": "SOLUTION", "job_id": "abc", "payload": {"grid": [["0"]]}}
    )
    assert ok, err


def test_validate_worker_message_rejects_missing_payload():
    ok, err = validate_worker_message({"type": "SOLUTION", "job_id": "abc"})
    assert not ok
    assert "payload" in err
