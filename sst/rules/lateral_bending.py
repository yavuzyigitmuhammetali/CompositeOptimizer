from __future__ import annotations

from sst.model.types import ANGLE_INDEX
from sst.rules.base import Rule, _normalize_angle_value


class LateralBendingRule(Rule):
    name = "LateralBending"
    supports_hard = False

    def _surface_angle_indices(self) -> list[int]:
        params = self.config.params or {}
        raw = params.get("surface_angles")
        if raw is None:
            return [ANGLE_INDEX["90"]]

        if isinstance(raw, str):
            items = [raw]
        elif isinstance(raw, (list, tuple, set)):
            items = list(raw)
        else:
            raise ValueError("surface_angles must be a list of angle strings")

        indices: list[int] = []
        seen = set()
        for item in items:
            idx = _normalize_angle_value(item)
            if idx is None:
                raise ValueError("surface_angles cannot include DROP")
            if idx in seen:
                continue
            indices.append(idx)
            seen.add(idx)

        if not indices:
            indices = [ANGLE_INDEX["90"]]
            self.notes = getattr(self, "notes", [])
            self.notes.append("surface_angles was empty; defaulted to ['90'].")
        return indices

    def add_soft(self, model, vars, data):
        cell_is = vars["cell_is"]
        R_full = data.get("R_full", data["R"])
        row_map = data.get("row_map_full_to_model", list(range(R_full)))
        P = data["P"]
        surface_angle_indices = self._surface_angle_indices()
        penalties = []
        for r_full in range(R_full):
            dist = min(r_full, R_full - 1 - r_full)
            if dist <= 0:
                continue
            weight = self.config.weight * dist
            r = row_map[r_full]
            for p in range(P):
                for idx in surface_angle_indices:
                    penalties.append((cell_is[r][p][idx], weight))
        return penalties

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        raise NotImplementedError("LateralBending is SOFT-only.")


__all__ = ["LateralBendingRule"]
