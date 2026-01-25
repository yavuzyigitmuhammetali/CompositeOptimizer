from __future__ import annotations

from typing import List, Optional, Sequence, Tuple

from ortools.sat.python import cp_model

from sst.model.helpers import (
    _bool_and,
    _bool_eq,
    _bool_neq,
    _bool_or,
    _enforce_if,
)
from sst.model.types import ANGLE_INDEX, RuleConfig

def _pct_to_fraction(value: Optional[float]) -> Optional[float]:
    if value is None:
        return None
    if value > 1.0:
        return value / 100.0
    return value


def _normalize_angle_value(value) -> Optional[int]:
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


class Rule:
    name = "Rule"
    supports_soft = True
    supports_hard = True

    def __init__(self, config: RuleConfig):
        self.config = config

    def apply_hard(
        self,
        model: cp_model.CpModel,
        vars,
        data,
        assumption: Optional[cp_model.BoolVar] = None,
    ) -> None:
        raise NotImplementedError

    def add_soft(self, model: cp_model.CpModel, vars, data) -> List[Tuple[cp_model.IntVar, int]]:
        raise NotImplementedError


__all__ = [
    "Rule",
    "_bool_eq",
    "_bool_neq",
    "_bool_and",
    "_bool_or",
    "_enforce_if",
    "_normalize_angle_value",
    "_pct_to_fraction",
]
