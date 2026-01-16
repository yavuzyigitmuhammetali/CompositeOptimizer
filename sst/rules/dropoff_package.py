from __future__ import annotations

from sst.rules.base import Rule, _enforce_if
from sst.rules.dropoff_helpers import ensure_drop_events


class DropOffPackageRule(Rule):
    name = "DropOffPackage"

    def add_soft(self, model, vars, data):
        R_full = data.get("R_full", data["R"])
        P = data["P"]
        window = int(self.config.params.get("window", 2))
        threshold = int(self.config.params.get("k", 1))
        if window <= 0 or window > R_full:
            return []
        drop_events = ensure_drop_events(model, vars, data)
        penalties = []
        for p in range(P - 1):
            for start in range(R_full - window + 1):
                window_drops = [drop_events[r][p] for r in range(start, start + window)]
                drop_count = model.NewIntVar(
                    0, window, f"drop_pack_count_{p}_{start}"
                )
                model.Add(drop_count == sum(window_drops))
                excess = model.NewIntVar(0, window, f"drop_pack_excess_{p}_{start}")
                model.Add(excess >= drop_count - threshold)
                penalties.append((excess, self.config.weight))
        return penalties

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        R_full = data.get("R_full", data["R"])
        P = data["P"]
        window = int(self.config.params.get("window", 2))
        threshold = int(self.config.params.get("k", 1))
        if window <= 0 or window > R_full:
            return None
        drop_events = ensure_drop_events(model, vars, data)
        for p in range(P - 1):
            for start in range(R_full - window + 1):
                window_drops = [drop_events[r][p] for r in range(start, start + window)]
                drop_count = model.NewIntVar(
                    0, window, f"drop_pack_count_h_{p}_{start}"
                )
                model.Add(drop_count == sum(window_drops))
                _enforce_if(model.Add(drop_count <= threshold), assumption)


__all__ = ["DropOffPackageRule"]
