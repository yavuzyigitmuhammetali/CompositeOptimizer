from __future__ import annotations

from typing import List, Set, Tuple

from sst.model.types import ANGLE_INDEX
from sst.rules.base import Rule, _bool_and, _bool_or, _enforce_if, _normalize_angle_value


_ANGLE_DEGREES = {
    ANGLE_INDEX["0"]: 0.0,
    ANGLE_INDEX["90"]: 90.0,
    ANGLE_INDEX["+45"]: 45.0,
    ANGLE_INDEX["-45"]: -45.0,
}
_ANGLE_ORDER = [
    ANGLE_INDEX["0"],
    ANGLE_INDEX["90"],
    ANGLE_INDEX["+45"],
    ANGLE_INDEX["-45"],
]


def _disorientation_deg(a_deg: float, b_deg: float) -> float:
    diff = abs(a_deg - b_deg)
    return min(diff, abs(diff - 180.0), abs(diff + 180.0))


class GeneralDisorientationRule(Rule):
    name = "GeneralDisorientation"

    def _allowed_pairs(self) -> Set[Tuple[int, int]]:
        cached = getattr(self, "_allowed_pairs_cache", None)
        if cached is not None:
            return cached

        params = self.config.params or {}
        max_delta = params.get("max_delta_deg", 45)
        try:
            max_delta = float(max_delta)
        except (TypeError, ValueError):
            raise ValueError("max_delta_deg must be a number")
        if max_delta < 0:
            raise ValueError("max_delta_deg must be >= 0")

        allow_same = bool(params.get("allow_same_angle", True))
        allowed_pairs = params.get("allowed_pairs")
        allow_matrix = params.get("allow_matrix")
        if allow_matrix is None:
            allow_matrix = params.get("allowed_matrix")

        allowed: Set[Tuple[int, int]] = set()

        if allowed_pairs is not None or allow_matrix is not None:
            if allowed_pairs is not None:
                if not isinstance(allowed_pairs, (list, tuple)):
                    raise ValueError("allowed_pairs must be a list of [a,b] pairs")
                for entry in allowed_pairs:
                    if not isinstance(entry, (list, tuple)) or len(entry) != 2:
                        raise ValueError("allowed_pairs entries must be length-2 pairs")
                    a_idx = _normalize_angle_value(entry[0])
                    b_idx = _normalize_angle_value(entry[1])
                    if a_idx is None or b_idx is None:
                        raise ValueError("DROP is not allowed in allowed_pairs")
                    allowed.add((a_idx, b_idx))
                    allowed.add((b_idx, a_idx))
            if allow_matrix is not None:
                if isinstance(allow_matrix, dict):
                    for key, values in allow_matrix.items():
                        a_idx = _normalize_angle_value(key)
                        if a_idx is None:
                            raise ValueError("DROP is not allowed in allowed_matrix")
                        if not isinstance(values, (list, tuple)):
                            raise ValueError("allowed_matrix values must be lists")
                        for value in values:
                            b_idx = _normalize_angle_value(value)
                            if b_idx is None:
                                raise ValueError("DROP is not allowed in allowed_matrix")
                            allowed.add((a_idx, b_idx))
                            allowed.add((b_idx, a_idx))
                elif isinstance(allow_matrix, (list, tuple)):
                    if len(allow_matrix) != len(_ANGLE_ORDER):
                        raise ValueError("allowed_matrix must be 4x4 or a dict")
                    for i, row in enumerate(allow_matrix):
                        if not isinstance(row, (list, tuple)) or len(row) != len(
                            _ANGLE_ORDER
                        ):
                            raise ValueError("allowed_matrix must be 4x4 or a dict")
                        for j, flag in enumerate(row):
                            if bool(flag):
                                allowed.add((_ANGLE_ORDER[i], _ANGLE_ORDER[j]))
                else:
                    raise ValueError("allowed_matrix must be a dict or 4x4 list")
        else:
            for a_idx, a_deg in _ANGLE_DEGREES.items():
                for b_idx, b_deg in _ANGLE_DEGREES.items():
                    if _disorientation_deg(a_deg, b_deg) <= max_delta + 1e-9:
                        allowed.add((a_idx, b_idx))

        if not allow_same:
            allowed = {(a, b) for (a, b) in allowed if a != b}

        self._allowed_pairs_cache = allowed
        return allowed

    def _bad_pairs(self) -> List[Tuple[int, int]]:
        cached = getattr(self, "_bad_pairs_cache", None)
        if cached is not None:
            return cached
        allowed = self._allowed_pairs()
        bad_pairs = []
        for a_idx in _ANGLE_ORDER:
            for b_idx in _ANGLE_ORDER:
                if (a_idx, b_idx) not in allowed:
                    bad_pairs.append((a_idx, b_idx))
        self._bad_pairs_cache = bad_pairs
        return bad_pairs

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        angle_is = vars["angle_is"]
        active = vars["active"]
        next_is_k = vars.get("next_is_k")
        R = data["R"]
        R_full = data.get("R_full", R)
        row_map = data.get("row_map_full_to_model")
        band_k = data.get("adjacency_band_k")
        P = data["P"]
        bad_pairs = self._bad_pairs()

        if not bad_pairs:
            return None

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
                        f"disorient_pair_active_h_{p}_{r}",
                    )
                    bad_terms = []
                    for a, b in bad_pairs:
                        bad_terms.append(
                            _bool_and(
                                model,
                                [angle_is[r][a], angle_is[r + 1][b]],
                                f"disorient_bad_{p}_{r}_{a}_{b}",
                            )
                        )
                    bad = _bool_or(model, bad_terms, f"disorient_bad_any_{p}_{r}")
                    violation = _bool_and(
                        model,
                        [pair_active, bad],
                        f"disorient_violation_{p}_{r}",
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
                        bad_terms = []
                        for a, b in bad_pairs:
                            bad_terms.append(
                                _bool_and(
                                    model,
                                    [angle_is[r_idx][a], angle_is[k_idx][b]],
                                    f"disorient_bad_{p}_{r}_{k}_{a}_{b}",
                                )
                            )
                        bad = _bool_or(
                            model, bad_terms, f"disorient_bad_any_{p}_{r}_{k}"
                        )
                        violation = _bool_and(
                            model,
                            [adj, bad],
                            f"disorient_violation_{p}_{r}_{k}",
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
        bad_pairs = self._bad_pairs()
        penalties = []

        if not bad_pairs:
            return penalties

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
                        f"disorient_pair_active_s_{p}_{r}",
                    )
                    bad_terms = []
                    for a, b in bad_pairs:
                        bad_terms.append(
                            _bool_and(
                                model,
                                [angle_is[r][a], angle_is[r + 1][b]],
                                f"disorient_bad_s_{p}_{r}_{a}_{b}",
                            )
                        )
                    bad = _bool_or(
                        model, bad_terms, f"disorient_bad_any_s_{p}_{r}"
                    )
                    violation = _bool_and(
                        model,
                        [pair_active, bad],
                        f"disorient_violation_s_{p}_{r}",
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
                        bad_terms = []
                        for a, b in bad_pairs:
                            bad_terms.append(
                                _bool_and(
                                    model,
                                    [angle_is[r_idx][a], angle_is[k_idx][b]],
                                    f"disorient_bad_s_{p}_{r}_{k}_{a}_{b}",
                                )
                            )
                        bad = _bool_or(
                            model, bad_terms, f"disorient_bad_any_s_{p}_{r}_{k}"
                        )
                        violation = _bool_and(
                            model,
                            [adj, bad],
                            f"disorient_violation_s_{p}_{r}_{k}",
                        )
                        penalties.append((violation, self.config.weight))
        return penalties


__all__ = ["GeneralDisorientationRule"]
