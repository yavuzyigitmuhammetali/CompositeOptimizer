from __future__ import annotations

import json
import queue
import threading
import time
from typing import Dict, Iterable, List, Optional, TextIO


def _reader(stream: TextIO, out_queue: "queue.Queue[Dict[str, object]]") -> None:
    for line in stream:
        raw = line.strip()
        if not raw:
            continue
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            payload = {"type": "RAW", "raw": raw}
        out_queue.put(payload)


def read_json_lines(
    stream: TextIO,
    *,
    timeout_s: float,
    stop_types: Optional[Iterable[str]] = None,
) -> List[Dict[str, object]]:
    stop_set = set(stop_types or [])
    out_queue: "queue.Queue[Dict[str, object]]" = queue.Queue()
    thread = threading.Thread(target=_reader, args=(stream, out_queue), daemon=True)
    thread.start()

    messages: List[Dict[str, object]] = []
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            message = out_queue.get(timeout=0.05)
        except queue.Empty:
            continue
        messages.append(message)
        if stop_set and message.get("type") in stop_set:
            break
    return messages
