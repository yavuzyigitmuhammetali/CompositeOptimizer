from __future__ import annotations

import math

from sst.rules.base import (
    Rule,
    _enforce_if,
    _normalize_angle_value,
    _pct_to_fraction,
)


class OrientationPercentageRule(Rule):
    name = "OrientationPercentage"

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        count_theta = vars["count_theta"]
        P = data["P"]
        min_pct = _pct_to_fraction(self.config.params.get("min_pct"))
        max_pct = _pct_to_fraction(self.config.params.get("max_pct"))
        special_max_raw = self.config.params.get("special_max_pct", {})
        special_max = {
            _normalize_angle_value(key): value
            for key, value in special_max_raw.items()
        }
        for p in range(P):
            t = data["T"][p]
            for a in range(4):
                max_pct_a = _pct_to_fraction(special_max.get(a, max_pct))
                if min_pct is not None:
                    min_count = int(math.ceil(min_pct * t))
                    _enforce_if(
                        model.Add(count_theta[p][a] >= min_count), assumption
                    )
                if max_pct_a is not None:
                    max_count = int(math.floor(max_pct_a * t))
                    _enforce_if(
                        model.Add(count_theta[p][a] <= max_count), assumption
                    )

    def add_soft(self, model, vars, data):
        count_theta = vars["count_theta"]
        P = data["P"]
        min_pct = _pct_to_fraction(self.config.params.get("min_pct"))
        max_pct = _pct_to_fraction(self.config.params.get("max_pct"))
        special_max_raw = self.config.params.get("special_max_pct", {})
        special_max = {
            _normalize_angle_value(key): value
            for key, value in special_max_raw.items()
        }
        penalties = []
        for p in range(P):
            t = data["T"][p]
            for a in range(4):
                max_pct_a = _pct_to_fraction(special_max.get(a, max_pct))
                if min_pct is not None:
                    min_count = int(math.ceil(min_pct * t))
                    under = model.NewIntVar(0, t, f"orient_under_{p}_{a}")
                    model.Add(count_theta[p][a] + under >= min_count)
                    penalties.append((under, self.config.weight))
                if max_pct_a is not None:
                    max_count = int(math.floor(max_pct_a * t))
                    over = model.NewIntVar(0, t, f"orient_over_{p}_{a}")
                    model.Add(count_theta[p][a] - over <= max_count)
                    penalties.append((over, self.config.weight))
        return penalties


__all__ = ["OrientationPercentageRule"]
