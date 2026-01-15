from __future__ import annotations

from sst.model.types import ANGLE_INDEX
from sst.rules.base import Rule, _bool_and, _bool_or


class CouplingRule(Rule):
    name = "Coupling"

    def add_soft(self, model, vars, data):
        angle_is = vars["angle_is"]
        active = vars["active"]
        next_is_k = vars.get("next_is_k")
        R = data["R"]
        R_full = data.get("R_full", R)
        row_map = data.get("row_map_full_to_model")
        band_k = data.get("adjacency_band_k")
        P = data["P"]
        plus_idx = ANGLE_INDEX["+45"]
        minus_idx = ANGLE_INDEX["-45"]
        penalties = []
        def in_band(idx: int) -> bool:
            if band_k is None:
                return True
            return idx < band_k or idx >= R_full - band_k
        for p in range(P):
            if next_is_k is None:
                for r in range(R - 1):
                    pair_active = _bool_and(
                        model,
                        [active[r][p], active[r + 1][p]],
                        f"pair_active_{p}_{r}",
                    )
                    case1 = _bool_and(
                        model,
                        [angle_is[r][plus_idx], angle_is[r + 1][minus_idx]],
                        f"couple_case1_{p}_{r}",
                    )
                    case2 = _bool_and(
                        model,
                        [angle_is[r][minus_idx], angle_is[r + 1][plus_idx]],
                        f"couple_case2_{p}_{r}",
                    )
                    pair_good = _bool_or(
                        model, [case1, case2], f"couple_good_{p}_{r}"
                    )
                    violation = _bool_and(
                        model,
                        [pair_active, pair_good.Not()],
                        f"couple_violation_{p}_{r}",
                    )
                    penalties.append((violation, self.config.weight))
            else:
                for r in range(R_full - 1):
                    if not in_band(r):
                        continue
                    for k in range(r + 1, R_full):
                        if not in_band(k):
                            continue
                        adj = next_is_k[r][k][p]
                        if adj is None:
                            continue
                        r_idx = row_map[r] if row_map else r
                        k_idx = row_map[k] if row_map else k
                        case1 = _bool_and(
                            model,
                            [angle_is[r_idx][plus_idx], angle_is[k_idx][minus_idx]],
                            f"couple_case1_{p}_{r}_{k}",
                        )
                        case2 = _bool_and(
                            model,
                            [angle_is[r_idx][minus_idx], angle_is[k_idx][plus_idx]],
                            f"couple_case2_{p}_{r}_{k}",
                        )
                        pair_good = _bool_or(
                            model, [case1, case2], f"couple_good_{p}_{r}_{k}"
                        )
                        violation = _bool_and(
                            model,
                            [adj, pair_good.Not()],
                            f"couple_violation_{p}_{r}_{k}",
                        )
                        penalties.append((violation, self.config.weight))
        return penalties

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        return None


__all__ = ["CouplingRule"]
