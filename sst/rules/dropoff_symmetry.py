from __future__ import annotations

from sst.rules.base import Rule, _bool_neq, _enforce_if
from sst.rules.dropoff_helpers import ensure_drop_events


class DropOffSymmetryRule(Rule):
    name = "DropOffSymmetry"

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        R_full = data.get("R_full", data["R"])
        P = data["P"]
        drop_events = ensure_drop_events(model, vars, data)
        for r in range(R_full):
            mirror = R_full - 1 - r
            if r >= mirror:
                continue
            for p in range(P - 1):
                _enforce_if(
                    model.Add(drop_events[r][p] == drop_events[mirror][p]),
                    assumption,
                )

    def add_soft(self, model, vars, data):
        R_full = data.get("R_full", data["R"])
        P = data["P"]
        drop_events = ensure_drop_events(model, vars, data)
        penalties = []
        for r in range(R_full):
            mirror = R_full - 1 - r
            if r >= mirror:
                continue
            for p in range(P - 1):
                mismatch = _bool_neq(
                    model,
                    drop_events[r][p],
                    drop_events[mirror][p],
                    f"drop_sym_mismatch_{r}_{p}",
                )
                penalties.append((mismatch, self.config.weight))
        return penalties


__all__ = ["DropOffSymmetryRule"]
