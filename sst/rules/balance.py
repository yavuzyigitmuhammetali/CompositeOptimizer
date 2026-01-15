from __future__ import annotations

from sst.model.types import ANGLE_INDEX
from sst.rules.base import Rule, _enforce_if


class BalanceRule(Rule):
    name = "Balance"

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        count_theta = vars["count_theta"]
        P = data["P"]
        plus_idx = ANGLE_INDEX["+45"]
        minus_idx = ANGLE_INDEX["-45"]
        for p in range(P):
            _enforce_if(
                model.Add(count_theta[p][plus_idx] == count_theta[p][minus_idx]),
                assumption,
            )

    def add_soft(self, model, vars, data):
        count_theta = vars["count_theta"]
        P = data["P"]
        plus_idx = ANGLE_INDEX["+45"]
        minus_idx = ANGLE_INDEX["-45"]
        penalties = []
        for p in range(P):
            max_t = data["T"][p]
            diff = model.NewIntVar(0, max_t, f"balance_diff_{p}")
            model.AddAbsEquality(
                diff, count_theta[p][plus_idx] - count_theta[p][minus_idx]
            )
            penalties.append((diff, self.config.weight))
        return penalties


__all__ = ["BalanceRule"]
