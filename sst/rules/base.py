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
from sst.model.normalization import normalize_angle_value as _normalize_angle_value
from sst.model.types import RuleConfig


def _pct_to_fraction(value: Optional[float]) -> Optional[float]:
    if value is None:
        return None
    if value > 1.0:
        return value / 100.0
    return value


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

    def add_soft(
        self, model: cp_model.CpModel, vars, data
    ) -> List[Tuple[cp_model.IntVar, int]]:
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
