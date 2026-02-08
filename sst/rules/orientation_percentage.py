from __future__ import annotations

import math

from sst.rules.base import (
    Rule,
    _enforce_if,
    _pct_to_fraction,
)

_GROUP_0 = "0"
_GROUP_90 = "90"
_GROUP_PM45 = "+/-45"


def _normalize_group_key(value: object) -> str:
    if value is None:
        raise ValueError("special_max_pct keys must not be null")
    if isinstance(value, bool):
        raise ValueError("special_max_pct keys must not be bool")
    if isinstance(value, (int, float)):
        raw = int(value)
        if raw in (0, 90, 45, -45):
            if raw == 0:
                return _GROUP_0
            if raw == 90:
                return _GROUP_90
            return _GROUP_PM45
        if raw in (0, 1, 2, 3):
            if raw == 0:
                return _GROUP_0
            if raw == 1:
                return _GROUP_90
            return _GROUP_PM45
        raise ValueError(f"Unknown special_max_pct key: {value}")
    text = str(value).strip().upper()
    if text in ("0", "0°"):
        return _GROUP_0
    if text in ("90", "90°"):
        return _GROUP_90
    if text in (
        "+/-45",
        "+/-45°",
        "±45",
        "±45°",
        "45+(-45)",
        "(45+(-45))",
        "+45/-45",
        "-45/+45",
        "PM45",
    ):
        return _GROUP_PM45
    if text in ("45", "+45", "+45°", "45°", "-45", "-45°"):
        return _GROUP_PM45
    raise ValueError(f"Unknown special_max_pct key: {value}")


def _special_max_by_group(params: dict) -> dict:
    raw = params.get("special_max_pct", {}) or {}
    if not isinstance(raw, dict):
        raise ValueError("special_max_pct must be a dict")
    special: dict = {}
    for key, value in raw.items():
        group = _normalize_group_key(key)
        pct = _pct_to_fraction(value)
        if pct is None:
            continue
        prev = special.get(group)
        if prev is None or pct < prev:
            special[group] = pct
    return special


class OrientationPercentageRule(Rule):
    name = "OrientationPercentage"

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        count_theta = vars["count_theta"]
        P = data["P"]
        min_pct = _pct_to_fraction(self.config.params.get("min_pct"))
        max_pct = _pct_to_fraction(self.config.params.get("max_pct"))
        special_max = _special_max_by_group(self.config.params or {})
        idx0 = 0
        idx90 = 1
        idx_plus = 2
        idx_minus = 3
        for p in range(P):
            t = data["T"][p]
            g0 = count_theta[p][idx0]
            g90 = count_theta[p][idx90]
            gpm = count_theta[p][idx_plus] + count_theta[p][idx_minus]
            groups = {
                _GROUP_0: g0,
                _GROUP_90: g90,
                _GROUP_PM45: gpm,
            }
            for group_key, group_count in groups.items():
                if min_pct is not None:
                    min_count = int(math.ceil(min_pct * t))
                    _enforce_if(
                        model.Add(group_count >= min_count), assumption
                    )
                max_pct_g = special_max.get(group_key, max_pct)
                if max_pct_g is not None:
                    max_count = int(math.floor(max_pct_g * t))
                    _enforce_if(
                        model.Add(group_count <= max_count), assumption
                    )

    def add_soft(self, model, vars, data):
        count_theta = vars["count_theta"]
        P = data["P"]
        min_pct = _pct_to_fraction(self.config.params.get("min_pct"))
        max_pct = _pct_to_fraction(self.config.params.get("max_pct"))
        special_max = _special_max_by_group(self.config.params or {})
        idx0 = 0
        idx90 = 1
        idx_plus = 2
        idx_minus = 3
        penalties = []
        for p in range(P):
            t = data["T"][p]
            g0 = count_theta[p][idx0]
            g90 = count_theta[p][idx90]
            gpm = count_theta[p][idx_plus] + count_theta[p][idx_minus]
            groups = {
                _GROUP_0: g0,
                _GROUP_90: g90,
                _GROUP_PM45: gpm,
            }
            for group_key, group_count in groups.items():
                group_id = (
                    "pm45" if group_key == _GROUP_PM45 else group_key.replace("+", "p")
                )
                if min_pct is not None:
                    min_count = int(math.ceil(min_pct * t))
                    under = model.NewIntVar(0, t, f"orient_under_{p}_{group_id}")
                    model.Add(group_count + under >= min_count)
                    penalties.append((under, self.config.weight))
                max_pct_g = special_max.get(group_key, max_pct)
                if max_pct_g is not None:
                    max_count = int(math.floor(max_pct_g * t))
                    over = model.NewIntVar(0, t, f"orient_over_{p}_{group_id}")
                    model.Add(group_count - over <= max_count)
                    penalties.append((over, self.config.weight))
        return penalties


__all__ = ["OrientationPercentageRule"]
