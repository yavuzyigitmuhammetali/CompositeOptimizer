from __future__ import annotations

from sst.model.types import ANGLE_INDEX
from sst.rules.base import Rule


class BucklingPlacementRule(Rule):
    name = "BucklingPlacement"
    supports_soft = True
    supports_hard = False

    def add_soft(self, model, vars, data):
        cell_is = vars["cell_is"]
        R_full = data.get("R_full", data["R"])
        row_map = data.get("row_map_full_to_model")
        if row_map is None:
            row_map = list(range(R_full))
        elif len(row_map) != R_full:
            raise ValueError("row_map_full_to_model length must match R_full.")
        R_model = len(cell_is)
        if "R" in data and data["R"] != R_model:
            raise ValueError(
                f"data['R'] mismatch: expected {R_model}, got {data['R']}."
            )
        if R_model:
            if "P" in data and data["P"] != len(cell_is[0]):
                raise ValueError(
                    "data['P'] mismatch: expected "
                    f"{len(cell_is[0])}, got {data['P']}."
                )
        P = data["P"]
        idx_plus = ANGLE_INDEX["+45"]
        idx_minus = ANGLE_INDEX["-45"]
        params = self.config.params or {}
        distance_power = int(params.get("distance_power", 2))
        if distance_power < 1:
            distance_power = 1
        ignore_first = int(params.get("ignore_first_n_surface", 0))
        if ignore_first < 0:
            ignore_first = 0
        max_dist = (R_full - 1) // 2 if R_full else 0
        weight_for_dist = [0] * (max_dist + 1)
        base_weight = self.config.weight
        if base_weight != 0:
            for dist in range(max_dist + 1):
                if dist < ignore_first:
                    continue
                effective_dist = dist - ignore_first + 1
                weight_for_dist[dist] = base_weight * (effective_dist**distance_power)
        weight_by_r = [0] * R_model
        for r_full in range(R_full):
            dist = min(r_full, R_full - 1 - r_full)
            weight = weight_for_dist[dist]
            if weight == 0:
                continue
            r = row_map[r_full]
            if r < 0 or r >= R_model:
                raise ValueError(
                    "row_map_full_to_model contains out-of-range index: "
                    f"{r} (expected 0..{R_model - 1})."
                )
            weight_by_r[r] += weight
        penalties = []
        # TODO: Consider per-panel normalization to avoid thick panels dominating
        # (e.g., scale weights by panel thickness or max_dist).
        for r, weight in enumerate(weight_by_r):
            if weight == 0:
                continue
            row_cells = cell_is[r]
            for p in range(P):
                penalties.append((row_cells[p][idx_plus], weight))
                penalties.append((row_cells[p][idx_minus], weight))
        return penalties

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        raise NotImplementedError("BucklingPlacement is SOFT-only.")


__all__ = ["BucklingPlacementRule"]
