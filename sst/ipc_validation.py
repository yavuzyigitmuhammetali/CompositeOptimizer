from __future__ import annotations

from typing import Any, Mapping, Optional, Tuple


def _to_int(value: Any) -> Optional[int]:
    if isinstance(value, bool):
        return None
    try:
        return int(value)
    except Exception:
        return None


def validate_run_event(event: Any) -> Tuple[bool, str]:
    """Validate controller->UI run events.

    This is intentionally lightweight (O(1) per event) to keep streaming UI updates fast.
    """
    if not isinstance(event, Mapping):
        return False, "event is not a mapping"
    event_type = event.get("type")
    if not isinstance(event_type, str) or not event_type:
        return False, "event.type must be a non-empty string"
    payload = event.get("payload")
    if not isinstance(payload, Mapping):
        return False, f"{event_type}.payload must be an object"

    def require_int(key: str) -> Optional[str]:
        if _to_int(payload.get(key)) is None:
            return f"{event_type}.payload.{key} must be an int"
        return None

    if event_type in {"TEST_RUN_STARTED", "LIVE_RUN_STARTED"}:
        for key in ("run_id", "seed", "top_n", "start_time_ms"):
            err = require_int(key)
            if err:
                return False, err
        if event_type == "LIVE_RUN_STARTED":
            for key in ("auto_next_time_sec", "auto_next_penalty"):
                err = require_int(key)
                if err:
                    return False, err
        return True, ""

    if event_type in {"TEST_SOLUTION_FOUND", "LIVE_SOLUTION_FOUND"}:
        for key in ("run_id", "solution_id", "timestamp_ms", "soft_penalty_total"):
            err = require_int(key)
            if err:
                return False, err
        signature = payload.get("signature")
        if not isinstance(signature, str) or not signature:
            return False, f"{event_type}.payload.signature must be a non-empty string"
        solution_payload = payload.get("payload")
        if not isinstance(solution_payload, Mapping):
            return False, f"{event_type}.payload.payload must be an object"
        leaderboard = payload.get("leaderboard")
        if leaderboard is not None and not isinstance(leaderboard, list):
            return (
                False,
                f"{event_type}.payload.leaderboard must be a list when present",
            )
        return True, ""

    if event_type == "LIVE_PHASE_CHANGED":
        err = require_int("run_id")
        if err:
            return False, err
        phase = payload.get("phase")
        if not isinstance(phase, str) or not phase:
            return False, "LIVE_PHASE_CHANGED.payload.phase must be a non-empty string"
        return True, ""

    if event_type == "LIVE_IDLE":
        err = require_int("run_id")
        if err:
            return False, err
        # status/elapsed are optional; keep compatibility with minimal payloads.
        return True, ""

    if event_type == "LIVE_BEST_UPDATED":
        err = require_int("best_penalty_so_far")
        if err:
            return False, err
        # These are optional floats; don't over-validate to keep compatibility.
        return True, ""

    if event_type == "LIVE_NEXT_TRIGGERED":
        for key in ("from_run_id", "to_run_id", "seed_old", "seed_new"):
            err = require_int(key)
            if err:
                return False, err
        reason = payload.get("reason")
        if not isinstance(reason, str) or not reason:
            return (
                False,
                "LIVE_NEXT_TRIGGERED.payload.reason must be a non-empty string",
            )
        # best_penalty_at_trigger may be None.
        return True, ""

    if event_type in {"TEST_RUN_STOPPED", "LIVE_RUN_STOPPED"}:
        for key in (
            "run_id",
            "stop_time_ms",
            "total_solutions_seen",
            "unique_solutions_seen",
        ):
            err = require_int(key)
            if err:
                return False, err
        # best_penalty may be None (never found a solution).
        return True, ""

    return False, f"unknown event type: {event_type}"


def validate_worker_message(message: Any) -> Tuple[bool, str]:
    """Validate worker->host IPC messages."""
    if not isinstance(message, Mapping):
        return False, "message is not a mapping"
    msg_type = message.get("type")
    if not isinstance(msg_type, str) or not msg_type:
        return False, "message.type must be a non-empty string"
    job_id = message.get("job_id")
    if job_id is not None and not isinstance(job_id, str):
        return False, "message.job_id must be a string when present"

    if msg_type in {"ACK"}:
        return True, ""
    if msg_type in {"SOLUTION", "PROGRESS", "DONE", "IDLE"}:
        payload = message.get("payload")
        if not isinstance(payload, Mapping):
            return False, f"{msg_type}.payload must be an object"
        return True, ""
    if msg_type == "ERROR":
        err_msg = message.get("message")
        if err_msg is not None and not isinstance(err_msg, str):
            return False, "ERROR.message must be a string when present"
        return True, ""

    return False, f"unknown message type: {msg_type}"
