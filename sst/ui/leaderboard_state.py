from __future__ import annotations

import json
from typing import Any, Dict, Iterable, List


def leaderboard_entry_fingerprint(entry: Dict[str, Any]) -> str:
    try:
        return json.dumps(
            entry,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
            default=str,
        )
    except Exception:
        return repr(entry)


def leaderboard_fingerprint(entries: Iterable[Dict[str, Any]]) -> List[str]:
    fingerprint: List[str] = []
    for entry in entries:
        if isinstance(entry, dict):
            fingerprint.append(leaderboard_entry_fingerprint(entry))
    return fingerprint
