from __future__ import annotations

import json
from dataclasses import dataclass
from hashlib import sha256
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple


def _canonical_json_bytes(value: Any) -> bytes:
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return text.encode("utf-8")


def signature_from_grid(grid: Sequence[Sequence[str]]) -> str:
    hasher = sha256()
    for row in grid:
        hasher.update(b"[")
        for cell in row:
            hasher.update(cell.encode("utf-8"))
            hasher.update(b"\x1f")
        hasher.update(b"]\n")
    return hasher.hexdigest()


def signature_from_payload(payload: Mapping[str, Any]) -> str:
    """Compute a deterministic signature for deduping identical solutions.

    Contract: stable hash of canonical JSON of payload core fields; must not include
    timestamps/IDs. We treat `grid` as the canonical core when present.
    """
    if "grid" in payload:
        return signature_from_grid(payload["grid"])
    else:
        # Fall back to a sanitized full payload if grid isn't present.
        core = dict(payload)
        core.pop("artifacts", None)
        core.pop("artifacts_dir", None)
        core.pop("request_path", None)
        core.pop("solution_dir", None)
        core.pop("run_id", None)
        core.pop("seed", None)
        core.pop("mode", None)
        core.pop("found_elapsed_ms", None)
        core.pop("timestamp_ms", None)
        core.pop("solution_id", None)
        return sha256(_canonical_json_bytes(core)).hexdigest()


def _sort_key(entry: Mapping[str, Any]) -> Tuple[int, int, int]:
    return (
        int(entry["soft_penalty_total"]),
        int(entry["timestamp_ms"]),
        int(entry["solution_id"]),
    )


@dataclass
class LeaderboardSnapshot:
    entries: List[Dict[str, Any]]
    changed: bool
    is_duplicate: bool


class Leaderboard:
    """Top-N live leaderboard with dedupe by signature."""

    def __init__(self, max_size: int) -> None:
        if int(max_size) <= 0:
            raise ValueError("max_size must be > 0")
        self._max_size = int(max_size)
        self._entries: List[Dict[str, Any]] = []
        self._seen_signatures: set[str] = set()
        self._duplicate_counts: Dict[str, int] = {}

    @property
    def max_size(self) -> int:
        return self._max_size

    def set_max_size(self, max_size: int) -> None:
        max_size = int(max_size)
        if max_size <= 0:
            raise ValueError("max_size must be > 0")
        if max_size == self._max_size:
            return
        self._max_size = max_size
        self._entries.sort(key=_sort_key)
        self._entries = self._entries[: self._max_size]

    def best_list(self) -> List[Dict[str, Any]]:
        return list(self._entries)

    def duplicate_count(self, signature: str) -> int:
        return int(self._duplicate_counts.get(signature, 0))

    def add_solution(self, entry: Dict[str, Any]) -> LeaderboardSnapshot:
        """Add a candidate solution and return whether Top-N list changed."""
        signature = str(entry.get("signature", ""))
        if not signature:
            raise ValueError("entry.signature is required")

        before = [(e["signature"], _sort_key(e)) for e in self._entries]

        if signature in self._seen_signatures:
            self._duplicate_counts[signature] = (
                self._duplicate_counts.get(signature, 0) + 1
            )
            return LeaderboardSnapshot(
                entries=self.best_list(), changed=False, is_duplicate=True
            )

        self._seen_signatures.add(signature)
        self._entries.append(entry)
        self._entries.sort(key=_sort_key)
        if len(self._entries) > self._max_size:
            self._entries = self._entries[: self._max_size]

        after = [(e["signature"], _sort_key(e)) for e in self._entries]
        changed = before != after
        return LeaderboardSnapshot(
            entries=self.best_list(), changed=changed, is_duplicate=False
        )
