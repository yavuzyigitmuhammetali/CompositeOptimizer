from __future__ import annotations

from sst.model.types import ANGLE_INDEX
from sst.rules.base import Rule


class BucklingPlacementRule(Rule):
    name = "BucklingPlacement"

    def add_soft(self, model, vars, data):
        cell_is = vars["cell_is"]
        R_full = data.get("R_full", data["R"])
        row_map = data.get("row_map_full_to_model", list(range(R_full)))
        P = data["P"]
        idx_plus = ANGLE_INDEX["+45"]
        idx_minus = ANGLE_INDEX["-45"]
        penalties = []
        for r_full in range(R_full):
            dist = min(r_full, R_full - 1 - r_full)
            if dist <= 0:
                continue
            weight = self.config.weight * dist
            r = row_map[r_full]
            for p in range(P):
                penalties.append((cell_is[r][p][idx_plus], weight))
                penalties.append((cell_is[r][p][idx_minus], weight))
        return penalties

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        return None


__all__ = ["BucklingPlacementRule"]
