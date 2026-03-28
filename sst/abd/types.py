from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Dict, List


def _deep_copy_json(value: Any) -> Any:
    try:
        return json.loads(json.dumps(value, ensure_ascii=False))
    except Exception:
        return value


@dataclass(frozen=True)
class AbdReport:
    units: Dict[str, Any]
    cards: List[Dict[str, Any]]
    panel_results: List[Dict[str, Any]]
    ply_results: List[Dict[str, Any]]
    warnings: List[str]
    solution_signature: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "units": _deep_copy_json(self.units),
            "cards": _deep_copy_json(self.cards),
            "panel_results": _deep_copy_json(self.panel_results),
            "ply_results": _deep_copy_json(self.ply_results),
            "warnings": [str(item) for item in self.warnings],
            "solution_signature": str(self.solution_signature),
        }

