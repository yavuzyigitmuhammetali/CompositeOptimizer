from __future__ import annotations

from sst.rules.base import Rule, _bool_and


class DropOffUniformRule(Rule):
    name = "DropOffUniform"

    def add_soft(self, model, vars, data):
        drop = vars["drop"]
        R = data["R"]
        R_full = data.get("R_full", R)
        row_map = data.get("row_map_full_to_model", list(range(R)))
        P = data["P"]
        window = int(self.config.params.get("window", 3))
        threshold = int(self.config.params.get("k", 1))
        penalties = []
        for p in range(P - 1):
            drop_events = []
            for r in range(R_full):
                r_idx = row_map[r]
                ev = _bool_and(
                    model,
                    [vars["active"][r_idx][p], vars["active"][r_idx][p + 1].Not()],
                    f"drop_event_{r}_{p}",
                )
                drop_events.append(ev)
            for start in range(R_full - window + 1):
                window_drops = drop_events[start : start + window]
                drop_count = model.NewIntVar(
                    0, window, f"drop_count_{p}_{start}"
                )
                model.Add(drop_count == sum(window_drops))
                excess = model.NewIntVar(0, window, f"drop_excess_{p}_{start}")
                model.Add(excess >= drop_count - threshold)
                penalties.append((excess, self.config.weight))
        return penalties

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        return None


__all__ = ["DropOffUniformRule"]
