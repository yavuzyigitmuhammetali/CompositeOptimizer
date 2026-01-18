from __future__ import annotations

from typing import List, Set, Tuple

from sst.model.types import ANGLE_INDEX
from sst.rules.base import Rule, _bool_and, _enforce_if, _normalize_angle_value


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

    def _build_linear_violations(self, model, vars, data):
        angle = vars["angle"]
        active = vars["active"]
        R = data["R"]
        R_full = data.get("R_full", R)
        row_map = data.get("row_map_full_to_model")
        band_k = data.get("adjacency_band_k")
        P = data["P"]
        bad_pairs = self._bad_pairs()
        if not bad_pairs:
            return []
        allowed_pairs = sorted(self._allowed_pairs())

        def in_band(idx: int) -> bool:
            if band_k is None:
                return True
            return idx < band_k or idx >= R_full - band_k

        none_symbol = 4
        violations = []
        for p in range(P):
            prev_angle = [
                model.NewIntVar(0, none_symbol, f"disorient_prev_angle_{p}_{i}")
                for i in range(R_full + 1)
            ]
            prev_inband = [
                model.NewBoolVar(f"disorient_prev_inband_{p}_{i}")
                for i in range(R_full + 1)
            ]
            model.Add(prev_angle[0] == none_symbol)
            model.Add(prev_inband[0] == 0)
            for i in range(R_full):
                r_idx = row_map[i] if row_map else i
                kept = active[r_idx][p]
                angle_i = angle[r_idx]

                prev_has = model.NewBoolVar(f"disorient_prev_has_{p}_{i}")
                model.Add(prev_angle[i] != none_symbol).OnlyEnforceIf(prev_has)
                model.Add(prev_angle[i] == none_symbol).OnlyEnforceIf(prev_has.Not())

                if in_band(i):
                    should_check = _bool_and(
                        model,
                        [prev_has, prev_inband[i], kept],
                        f"disorient_should_{p}_{i}",
                    )
                else:
                    should_check = model.NewBoolVar(f"disorient_should_{p}_{i}")
                    model.Add(should_check == 0)

                violation = model.NewBoolVar(f"disorient_violation_{p}_{i}")
                model.Add(violation == 0).OnlyEnforceIf(should_check.Not())
                model.AddAllowedAssignments(
                    [prev_angle[i], angle_i], bad_pairs
                ).OnlyEnforceIf([should_check, violation])
                model.AddAllowedAssignments(
                    [prev_angle[i], angle_i], allowed_pairs
                ).OnlyEnforceIf([should_check, violation.Not()])
                violations.append(violation)

                model.Add(prev_angle[i + 1] == angle_i).OnlyEnforceIf(kept)
                if in_band(i):
                    model.Add(prev_inband[i + 1] == 1).OnlyEnforceIf(kept)
                else:
                    model.Add(prev_inband[i + 1] == 0).OnlyEnforceIf(kept)
                model.Add(prev_angle[i + 1] == prev_angle[i]).OnlyEnforceIf(kept.Not())
                model.Add(prev_inband[i + 1] == prev_inband[i]).OnlyEnforceIf(
                    kept.Not()
                )
        return violations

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
        violations = self._build_linear_violations(model, vars, data)
        if not violations:
            return None
        _enforce_if(model.Add(sum(violations) == 0), assumption)

    def add_soft(self, model, vars, data):
        penalties = []
        violations = self._build_linear_violations(model, vars, data)
        for violation in violations:
            penalties.append((violation, self.config.weight))
        return penalties


__all__ = ["GeneralDisorientationRule"]
