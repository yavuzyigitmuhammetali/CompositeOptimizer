import json
import queue
import subprocess
import sys
import threading
import time
from typing import Dict, List

import pytest

pytestmark = pytest.mark.smoke


def _live_mode_request() -> Dict[str, object]:
    return {
        "panels": [
            {"name": "P1", "count0": 2, "count90": 2, "count45": 0, "countm45": 0}
        ],
        "rules": [],
        "drop_off": {"enabled": False},
        "solve": {
            "mode": "live",
            "deterministic": True,
            "num_search_workers": 1,
            "random_seed": 1,
        },
    }


def _test_mode_request() -> Dict[str, object]:
    return {
        "panels": [
            {"name": "P1", "count0": 2, "count90": 2, "count45": 0, "countm45": 0}
        ],
        "rules": [],
        "drop_off": {"enabled": False},
        "solve": {
            "mode": "test",
            "deterministic": True,
            "num_search_workers": 8,
            "random_seed": 1,
        },
    }


def _collect_types(messages: List[Dict[str, object]]) -> List[str]:
    return [msg.get("type") for msg in messages if isinstance(msg, dict)]


def test_worker_ipc_live_stream_and_stop_smoke():
    proc = subprocess.Popen(
        [sys.executable, "-m", "sst.worker_main"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )
    assert proc.stdout is not None
    out_queue: "queue.Queue[Dict[str, object]]" = queue.Queue()

    def _reader() -> None:
        assert proc.stdout is not None
        for line in proc.stdout:
            raw = line.strip()
            if not raw:
                continue
            try:
                out_queue.put(json.loads(raw))
            except json.JSONDecodeError:
                out_queue.put({"type": "RAW", "raw": raw})

    thread = threading.Thread(target=_reader, daemon=True)
    thread.start()

    job = {
        "type": "JOB",
        "job_id": "live-1",
        "payload": _live_mode_request(),
    }
    assert proc.stdin is not None
    proc.stdin.write(json.dumps(job) + "\n")
    proc.stdin.flush()

    messages: List[Dict[str, object]] = []
    saw_solution = False
    deadline = time.monotonic() + 8.0
    while time.monotonic() < deadline:
        try:
            msg = out_queue.get(timeout=0.05)
        except queue.Empty:
            continue
        messages.append(msg)
        msg_type = msg.get("type")
        if msg_type == "ERROR":
            stderr = proc.stderr.read() if proc.stderr else ""
            pytest.fail(f"worker returned ERROR. stderr: {stderr}")
        if msg_type == "SOLUTION" and not saw_solution:
            payload = msg.get("payload", {})
            assert isinstance(payload, dict)
            assert isinstance(payload.get("found_elapsed_ms"), int)
            saw_solution = True
            stop = {"type": "STOP", "job_id": "live-1"}
            proc.stdin.write(json.dumps(stop) + "\n")
            proc.stdin.flush()
        if msg_type == "DONE":
            break

    types = _collect_types(messages)
    assert "DONE" in types, f"messages: {messages}"
    assert "SOLUTION" in types, f"messages: {messages}"

    proc.stdin.close()
    proc.wait(timeout=5.0)
    assert proc.returncode == 0


def test_worker_ipc_test_stream_includes_found_elapsed_ms():
    proc = subprocess.Popen(
        [sys.executable, "-m", "sst.worker_main"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )
    assert proc.stdout is not None
    out_queue: "queue.Queue[Dict[str, object]]" = queue.Queue()

    def _reader() -> None:
        assert proc.stdout is not None
        for line in proc.stdout:
            raw = line.strip()
            if not raw:
                continue
            try:
                out_queue.put(json.loads(raw))
            except json.JSONDecodeError:
                out_queue.put({"type": "RAW", "raw": raw})

    thread = threading.Thread(target=_reader, daemon=True)
    thread.start()

    job = {"type": "JOB", "job_id": "test-1", "payload": _test_mode_request()}
    assert proc.stdin is not None
    proc.stdin.write(json.dumps(job) + "\n")
    proc.stdin.flush()

    messages: List[Dict[str, object]] = []
    saw_solution = False
    deadline = time.monotonic() + 8.0
    while time.monotonic() < deadline:
        try:
            msg = out_queue.get(timeout=0.05)
        except queue.Empty:
            continue
        messages.append(msg)
        msg_type = msg.get("type")
        if msg_type == "ERROR":
            stderr = proc.stderr.read() if proc.stderr else ""
            pytest.fail(f"worker returned ERROR. stderr: {stderr}")
        if msg_type == "SOLUTION" and not saw_solution:
            payload = msg.get("payload", {})
            assert isinstance(payload, dict)
            assert isinstance(payload.get("found_elapsed_ms"), int)
            saw_solution = True
            stop = {"type": "STOP", "job_id": "test-1"}
            proc.stdin.write(json.dumps(stop) + "\n")
            proc.stdin.flush()
        if msg_type == "DONE":
            break

    types = _collect_types(messages)
    assert "DONE" in types, f"messages: {messages}"
    assert "SOLUTION" in types, f"messages: {messages}"

    proc.stdin.close()
    proc.wait(timeout=5.0)
    assert proc.returncode == 0
