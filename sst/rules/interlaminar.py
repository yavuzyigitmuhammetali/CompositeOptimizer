from __future__ import annotations

from sst.model.types import ANGLE_INDEX
from sst.rules.base import Rule, _bool_and, _bool_or, _enforce_if


class InterlaminarShearRule(Rule):
    name = "InterlaminarShear"

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        angle_is = vars["angle_is"]
        active = vars["active"]
        next_is_k = vars.get("next_is_k")
        R = data["R"]
        R_full = data.get("R_full", R)
        row_map = data.get("row_map_full_to_model")
        band_k = data.get("adjacency_band_k")
        P = data["P"]
        idx0 = ANGLE_INDEX["0"]
        idx90 = ANGLE_INDEX["90"]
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
                        f"pair_active_h_{p}_{r}",
                    )
                    case1 = _bool_and(
                        model,
                        [angle_is[r][idx0], angle_is[r + 1][idx90]],
                        f"shear_case1_{p}_{r}",
                    )
                    case2 = _bool_and(
                        model,
                        [angle_is[r][idx90], angle_is[r + 1][idx0]],
                        f"shear_case2_{p}_{r}",
                    )
                    bad = _bool_or(model, [case1, case2], f"shear_bad_{p}_{r}")
                    violation = _bool_and(
                        model, [pair_active, bad], f"shear_violation_{p}_{r}"
                    )
                    _enforce_if(model.Add(violation == 0), assumption)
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
                            [angle_is[r_idx][idx0], angle_is[k_idx][idx90]],
                            f"shear_case1_{p}_{r}_{k}",
                        )
                        case2 = _bool_and(
                            model,
                            [angle_is[r_idx][idx90], angle_is[k_idx][idx0]],
                            f"shear_case2_{p}_{r}_{k}",
                        )
                        bad = _bool_or(
                            model, [case1, case2], f"shear_bad_{p}_{r}_{k}"
                        )
                        violation = _bool_and(
                            model, [adj, bad], f"shear_violation_{p}_{r}_{k}"
                        )
                        _enforce_if(model.Add(violation == 0), assumption)

    def add_soft(self, model, vars, data):
        angle_is = vars["angle_is"]
        active = vars["active"]
        next_is_k = vars.get("next_is_k")
        R = data["R"]
        R_full = data.get("R_full", R)
        row_map = data.get("row_map_full_to_model")
        band_k = data.get("adjacency_band_k")
        P = data["P"]
        idx0 = ANGLE_INDEX["0"]
        idx90 = ANGLE_INDEX["90"]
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
                        f"pair_active_s_{p}_{r}",
                    )
                    case1 = _bool_and(
                        model,
                        [angle_is[r][idx0], angle_is[r + 1][idx90]],
                        f"shear_case1s_{p}_{r}",
                    )
                    case2 = _bool_and(
                        model,
                        [angle_is[r][idx90], angle_is[r + 1][idx0]],
                        f"shear_case2s_{p}_{r}",
                    )
                    bad = _bool_or(
                        model, [case1, case2], f"shear_bad_s_{p}_{r}"
                    )
                    violation = _bool_and(
                        model, [pair_active, bad], f"shear_violation_s_{p}_{r}"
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
                            [angle_is[r_idx][idx0], angle_is[k_idx][idx90]],
                            f"shear_case1s_{p}_{r}_{k}",
                        )
                        case2 = _bool_and(
                            model,
                            [angle_is[r_idx][idx90], angle_is[k_idx][idx0]],
                            f"shear_case2s_{p}_{r}_{k}",
                        )
                        bad = _bool_or(
                            model, [case1, case2], f"shear_bad_s_{p}_{r}_{k}"
                        )
                        violation = _bool_and(
                            model, [adj, bad], f"shear_violation_s_{p}_{r}_{k}"
                        )
                        penalties.append((violation, self.config.weight))
        return penalties


__all__ = ["InterlaminarShearRule"]
