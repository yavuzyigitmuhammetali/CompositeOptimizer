from __future__ import annotations

from sst.model.types import ANGLE_INDEX
from sst.rules.base import Rule, _bool_and, _bool_or, _enforce_if


class ExternalPliesRule(Rule):
    name = "ExternalPlies"

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        angle_is = vars["angle_is"]
        active = vars["active"]
        P = data["P"]
        R_full = data.get("R_full", data["R"])
        row_map = data.get("row_map_full_to_model", list(range(R_full)))
        plus_idx = ANGLE_INDEX["+45"]
        minus_idx = ANGLE_INDEX["-45"]
        for p in range(P):
            surface = []
            for r in range(R_full):
                r_idx = row_map[r]
                surf = model.NewBoolVar(f"surface_{p}_{r}")
                model.AddImplication(surf, active[r_idx][p])
                for t in range(r):
                    model.AddImplication(surf, active[row_map[t]][p].Not())
                surface.append(surf)
            _enforce_if(model.Add(sum(surface) == 1), assumption)
            for r in range(R_full):
                r_idx = row_map[r]
                is_pm = _bool_or(
                    model,
                    [angle_is[r_idx][plus_idx], angle_is[r_idx][minus_idx]],
                    f"pm45_surface_{p}_{r}",
                )
                _enforce_if(model.AddImplication(surface[r], is_pm), assumption)

    def add_soft(self, model, vars, data):
        angle_is = vars["angle_is"]
        active = vars["active"]
        next_is_k = vars.get("next_is_k")
        has_below = vars.get("has_below")
        P = data["P"]
        R_full = data.get("R_full", data["R"])
        row_map = data.get("row_map_full_to_model", list(range(R_full)))
        plus_idx = ANGLE_INDEX["+45"]
        minus_idx = ANGLE_INDEX["-45"]
        penalties = []
        for p in range(P):
            surface = []
            for r in range(R_full):
                r_idx = row_map[r]
                surf = model.NewBoolVar(f"surface_s_{p}_{r}")
                model.AddImplication(surf, active[r_idx][p])
                for t in range(r):
                    model.AddImplication(surf, active[row_map[t]][p].Not())
                surface.append(surf)
            model.Add(sum(surface) == 1)
            for r in range(R_full):
                r_idx = row_map[r]
                is_pm = _bool_or(
                    model,
                    [angle_is[r_idx][plus_idx], angle_is[r_idx][minus_idx]],
                    f"pm45_surface_s_{p}_{r}",
                )
                violation = _bool_and(
                    model,
                    [surface[r], is_pm.Not()],
                    f"ext_ply_violation_{p}_{r}",
                )
                penalties.append((violation, self.config.weight))
            if next_is_k is None or has_below is None:
                continue
            for r in range(R_full):
                r_idx = row_map[r]
                if has_below[r][p] is None:
                    continue
                surface_pm = _bool_and(
                    model,
                    [
                        surface[r],
                        _bool_or(
                            model,
                            [
                                angle_is[r_idx][plus_idx],
                                angle_is[r_idx][minus_idx],
                            ],
                            f"surface_pm45_{p}_{r}",
                        ),
                    ],
                    f"surface_pm_{p}_{r}",
                )
                good_pairs = []
                for k in range(r + 1, R_full):
                    adj = next_is_k[r][k][p]
                    if adj is None:
                        continue
                    k_idx = row_map[k]
                    good = _bool_and(
                        model,
                        [
                            adj,
                            angle_is[r_idx][plus_idx],
                            angle_is[k_idx][minus_idx],
                        ],
                        f"surface_pair_good_{p}_{r}_{k}",
                    )
                    good_pairs.append(good)
                if not good_pairs:
                    continue
                good_any = _bool_or(
                    model, good_pairs, f"surface_pair_good_any_{p}_{r}"
                )
                needs_pair = _bool_and(
                    model,
                    [surface_pm, has_below[r][p]],
                    f"surface_pair_need_{p}_{r}",
                )
                pref_violation = _bool_and(
                    model,
                    [needs_pair, good_any.Not()],
                    f"surface_pair_violation_{p}_{r}",
                )
                penalties.append((pref_violation, self.config.weight))
        return penalties


__all__ = ["ExternalPliesRule"]
