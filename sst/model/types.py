from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional


ANGLE_STRINGS = ["0", "90", "+45", "-45"]
ANGLE_INDEX = {"0": 0, "90": 1, "+45": 2, "-45": 3}


class CountsSemantics(str, Enum):
    EXACT = "EXACT"
    SPARSE = "SPARSE"


def normalize_counts_semantics(value) -> CountsSemantics:
    if value is None:
        return CountsSemantics.EXACT
    if isinstance(value, CountsSemantics):
        return value
    text = str(value).strip().upper()
    if text == CountsSemantics.EXACT.value:
        return CountsSemantics.EXACT
    if text == CountsSemantics.SPARSE.value:
        return CountsSemantics.SPARSE
    raise ValueError(f"Unknown counts semantics: {value}")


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
    "CountsSemantics",
    "RuleConfig",
    "SSTSolution",
    "normalize_counts_semantics",
]
