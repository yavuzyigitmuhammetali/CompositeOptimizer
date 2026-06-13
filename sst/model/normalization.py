from __future__ import annotations

from typing import List, Optional, Sequence

from sst.model.types import ANGLE_INDEX


def normalize_angle_value(value) -> Optional[int]:
    if value is None:
        return None
    if isinstance(value, str):
        text = value.strip().upper()
        if text == "DROP":
            return None
        if text in ANGLE_INDEX:
            return ANGLE_INDEX[text]
        raise ValueError(f"Unknown angle value: {value}")
    if isinstance(value, int):
        if value == 0:
            return 0
        if value == 90:
            return 1
        if value == 45:
            return 2
        if value == -45:
            return 3
        raise ValueError(f"Unknown angle value: {value}")
    raise ValueError(f"Unsupported angle type: {type(value)}")


def normalize_targets(
    targets: Optional[Sequence[object]],
    panel_count: int,
    *,
    missing: str,
    missing_error: str = "targets are required for exact-count Basic Mode.",
) -> List[List[int]]:
    if targets is None:
        if missing == "empty":
            return []
        if missing == "zeros":
            return [[0, 0, 0, 0] for _ in range(panel_count)]
        if missing == "error":
            raise ValueError(missing_error)
        raise ValueError(f"Unknown missing target policy: {missing}")
    if len(targets) != panel_count:
        raise ValueError("targets length must match panel count")
    normalized = []
    for entry in targets:
        if isinstance(entry, dict):
            counts = [0, 0, 0, 0]
            for key, val in entry.items():
                idx = normalize_angle_value(key)
                if idx is None:
                    raise ValueError("DROP not allowed in targets")
                counts[idx] = int(val)
            normalized.append(counts)
        else:
            if len(entry) != 4:
                raise ValueError("targets entries must have 4 values")
            normalized.append([int(v) for v in entry])
    return normalized
