from __future__ import annotations

import json
import os
import select
import sys
import threading
import time
from typing import Any, Dict, List, Optional

from sst.api.basic_mode_service import solve_basic_mode


# Global stop flag for the current job
_stop_requested = threading.Event()
_current_job_id: Optional[str] = None


def _write_message(message: Dict[str, Any]) -> None:
    """Write a JSON message to stdout."""
    sys.stdout.write(json.dumps(message) + "\n")
    sys.stdout.flush()


def _send_progress(job_id: str, stage: str, msg: str, elapsed_s: float = 0.0, best_score: Optional[int] = None) -> None:
    """Send a PROGRESS message."""
    payload: Dict[str, Any] = {
        "stage": stage,
        "msg": msg,
        "elapsed_s": elapsed_s,
    }
    if best_score is not None:
        payload["best_score"] = best_score
    _write_message({
        "type": "PROGRESS",
        "job_id": job_id,
        "payload": payload,
    })


def _send_solution(job_id: str, rank: int, sol: Dict[str, Any]) -> None:
    """Send a SOLUTION message."""
    summary = {
        "status": sol.get("status"),
        "objective_value": sol.get("objective_value"),
    }
    _write_message({
        "type": "SOLUTION",
        "job_id": job_id,
        "rank": rank,
        "payload": {
            "summary": summary,
            "grid": sol.get("grid"),
            "rule_report": sol.get("rule_report"),
            "metrics": sol.get("metrics"),
            "artifacts": sol.get("artifacts", {}),
        },
    })


def _handle_job(job_id: str, payload: Dict[str, Any]) -> None:
    """Handle a JOB message."""
    global _current_job_id
    _current_job_id = job_id
    _stop_requested.clear()

    start_time = time.monotonic()

    # Send ACK
    _write_message({
        "type": "ACK",
        "job_id": job_id,
    })

    # Send initial progress
    _send_progress(job_id, "starting", "Validating input...", 0.0)

    try:
        response = solve_basic_mode(payload)
    except Exception as exc:
        _write_message({
            "type": "ERROR",
            "job_id": job_id,
            "error_code": "SOLVE_ERROR",
            "message": str(exc),
        })
        return

    elapsed = time.monotonic() - start_time
    data = response.to_dict()
    solutions = data.get("solutions", [])
    status = data.get("status", "UNKNOWN")

    # Send progress update
    _send_progress(job_id, "completed", f"Solve completed: {status}", elapsed)

    # Send each solution
    for rank, sol in enumerate(solutions, start=1):
        if _stop_requested.is_set():
            break
        _send_solution(job_id, rank, sol)

    # Send DONE
    final_status = status
    if _stop_requested.is_set():
        final_status = "STOPPED"

    _write_message({
        "type": "DONE",
        "job_id": job_id,
        "payload": {
            "status": final_status,
            "solution_count": len(solutions),
            "elapsed_s": elapsed,
        },
    })


def _handle_stop(job_id: str) -> None:
    """Handle a STOP message."""
    global _current_job_id
    if _current_job_id == job_id:
        _stop_requested.set()
        _write_message({
            "type": "ACK",
            "job_id": job_id,
        })


def _process_message(message: Dict[str, Any]) -> bool:
    """Process a single message. Returns True if should continue, False to exit."""
    if not isinstance(message, dict):
        raise ValueError("Message must be a JSON object.")

    msg_type = message.get("type")
    job_id = str(message.get("job_id", ""))

    if msg_type == "JOB":
        payload = message.get("payload")
        if not isinstance(payload, dict):
            raise ValueError("JOB payload must be a JSON object.")
        _handle_job(job_id, payload)
        return True
    elif msg_type == "STOP":
        _handle_stop(job_id)
        return True
    else:
        raise ValueError(f"Unsupported message type: {msg_type!r}")


def main() -> int:
    """Main entry point for the worker process."""
    job_id: Optional[str] = None

    for line in sys.stdin:
        raw = line.strip()
        if not raw:
            continue

        try:
            message = json.loads(raw)
            job_id = str(message.get("job_id", ""))
            _process_message(message)
        except json.JSONDecodeError as exc:
            _write_message({
                "type": "ERROR",
                "job_id": job_id or "",
                "error_code": "JSON_PARSE_ERROR",
                "message": str(exc),
            })
            return 1
        except Exception as exc:
            _write_message({
                "type": "ERROR",
                "job_id": job_id or "",
                "error_code": "INTERNAL_ERROR",
                "message": str(exc),
            })
            return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
