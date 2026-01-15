from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional


ANGLE_STRINGS = ["0", "90", "+45", "-45"]
ANGLE_INDEX = {"0": 0, "90": 1, "+45": 2, "-45": 3}


@dataclass
class RuleConfig:
    enabled: bool = True
    mode: str = "SOFT"
    weight: int = 1
    params: Dict = field(default_factory=dict)


@dataclass
class SSTSolution:
    status: str
    objective_value: Optional[int]
    grid: List[List[str]]
    rule_report: Dict[str, Dict[str, int]]
    notes: Dict[str, str] = field(default_factory=dict)
    infeasible_assumptions: List[str] = field(default_factory=list)
    stats: Dict[str, int] = field(default_factory=dict)
    stage_reports: List[Dict[str, object]] = field(default_factory=list)


__all__ = [
    "ANGLE_INDEX",
    "ANGLE_STRINGS",
    "RuleConfig",
    "SSTSolution",
]
