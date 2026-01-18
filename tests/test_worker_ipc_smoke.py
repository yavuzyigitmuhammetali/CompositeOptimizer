import json
import subprocess
import sys
from typing import Dict, List

import pytest

from tests.utils_ipc import read_json_lines


pytestmark = pytest.mark.smoke


def _basic_mode_request() -> Dict[str, object]:
    return {
        "panels": [
            {"name": "P1", "count0": 2, "count90": 2, "count45": 0, "countm45": 0}
        ],
        "rules": [],
        "solve": {
            "mode": "single_best",
            "time_limit_s": 0.4,
            "slice_time_s": 0.1,
            "deterministic": True,
            "num_search_workers": 1,
            "random_seed": 1,
        },
    }


def _collect_types(messages: List[Dict[str, object]]) -> List[str]:
    return [msg.get("type") for msg in messages if isinstance(msg, dict)]


def test_worker_ipc_roundtrip_smoke():
    proc = subprocess.Popen(
        [sys.executable, "-m", "sst.worker_main"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )
    job = {
        "type": "JOB",
        "job_id": "smoke-1",
        "payload": _basic_mode_request(),
    }
    assert proc.stdin is not None
    proc.stdin.write(json.dumps(job) + "\n")
    proc.stdin.flush()
    proc.stdin.close()

    assert proc.stdout is not None
    messages = read_json_lines(proc.stdout, timeout_s=5.0, stop_types={"DONE", "ERROR"})
    proc.wait(timeout=5.0)

    types = _collect_types(messages)
    if "ERROR" in types:
        stderr = proc.stderr.read() if proc.stderr else ""
        pytest.fail(f"worker returned ERROR. stderr: {stderr}")

    assert "DONE" in types, f"messages: {messages}"
    assert "SOLUTION" in types or any(
        msg.get("type") == "DONE" and msg.get("payload", {}).get("solution_count")
        for msg in messages
    )
    assert proc.returncode == 0
