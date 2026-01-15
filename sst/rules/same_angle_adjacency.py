from __future__ import annotations

from sst.rules.base import Rule, _bool_and, _bool_or


class SameAngleAdjacencyRule(Rule):
    name = "SameAngleAdjacency"

    def add_soft(self, model, vars, data):
        angle_is = vars["angle_is"]
        active = vars["active"]
        next_is_k = vars.get("next_is_k")
        R = data["R"]
        R_full = data.get("R_full", R)
        row_map = data.get("row_map_full_to_model")
        band_k = data.get("adjacency_band_k")
        P = data["P"]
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
                        f"same_angle_pair_active_{p}_{r}",
                    )
                    same_terms = []
                    for a in range(4):
                        same = _bool_and(
                            model,
                            [angle_is[r][a], angle_is[r + 1][a]],
                            f"same_angle_{p}_{r}_{a}",
                        )
                        same_terms.append(same)
                    same_any = _bool_or(
                        model, same_terms, f"same_angle_any_{p}_{r}"
                    )
                    violation = _bool_and(
                        model,
                        [pair_active, same_any],
                        f"same_angle_violation_{p}_{r}",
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
                        same_terms = []
                        for a in range(4):
                            same = _bool_and(
                                model,
                                [angle_is[r_idx][a], angle_is[k_idx][a]],
                                f"same_angle_{p}_{r}_{k}_{a}",
                            )
                            same_terms.append(same)
                        same_any = _bool_or(
                            model, same_terms, f"same_angle_any_{p}_{r}_{k}"
                        )
                        violation = _bool_and(
                            model,
                            [adj, same_any],
                            f"same_angle_violation_{p}_{r}_{k}",
                        )
                        penalties.append((violation, self.config.weight))
        return penalties

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        return None


__all__ = ["SameAngleAdjacencyRule"]
