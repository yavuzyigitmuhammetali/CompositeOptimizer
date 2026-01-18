from __future__ import annotations

import json
import sys
from typing import Any, Dict, Optional

from sst.api.basic_mode_service import solve_basic_mode


def _write_message(message: Dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(message) + "\n")
    sys.stdout.flush()


def _handle_job(job_id: str, payload: Dict[str, Any]) -> None:
    response = solve_basic_mode(payload)
    data = response.to_dict()
    solutions = data.get("solutions", [])
    if solutions:
        sol = solutions[0]
        summary = {
            "status": data.get("status"),
            "solution_count": len(solutions),
            "objective_value": sol.get("objective_value"),
        }
        _write_message(
            {
                "type": "SOLUTION",
                "job_id": job_id,
                "payload": {"summary": summary, "grid": sol.get("grid")},
            }
        )
    _write_message(
        {
            "type": "DONE",
            "job_id": job_id,
            "payload": {"status": data.get("status"), "solution_count": len(solutions)},
        }
    )


def main() -> int:
    for line in sys.stdin:
        raw = line.strip()
        if not raw:
            continue
        job_id: Optional[str] = None
        try:
            message = json.loads(raw)
            if not isinstance(message, dict):
                raise ValueError("Message must be a JSON object.")
            msg_type = message.get("type")
            job_id = str(message.get("job_id", ""))
            if msg_type != "JOB":
                raise ValueError(f"Unsupported message type: {msg_type!r}")
            payload = message.get("payload")
            if not isinstance(payload, dict):
                raise ValueError("JOB payload must be a JSON object.")
            _handle_job(job_id, payload)
        except Exception as exc:
            _write_message(
                {
                    "type": "ERROR",
                    "job_id": job_id or "",
                    "message": str(exc),
                }
            )
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
