from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict


def entry_export_stem(
    entry: Dict[str, Any],
    *,
    prefix: str,
    payload: Dict[str, Any],
    is_manual_variant: bool,
) -> str:
    solution_id = entry.get("solution_id", payload.get("solution_id", ""))
    if is_manual_variant:
        return f"{prefix}_variant_{solution_id or 'manual'}"
    run_id = payload.get("run_id", entry.get("run_id", ""))
    return f"{prefix}_run{run_id}_id{solution_id}"


def write_json_file(path: Path, payload: Dict[str, Any]) -> None:
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


__all__ = ["entry_export_stem", "write_json_file"]
