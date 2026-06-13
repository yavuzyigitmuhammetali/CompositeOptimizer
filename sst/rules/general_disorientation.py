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

        def map_row(r_full: int) -> int:
            return row_map[r_full] if row_map else r_full

        def in_band(idx: int) -> bool:
            if band_k is None:
                return True
            k = int(band_k)
            if k <= 0:
                return False
            return idx < k or idx >= R_full - k

        none_symbol = 4
        violations = []

        def build_segment(
            *,
            panel: int,
            rows_full: List[int],
            prev_init,
            seg_label: str,
        ):
            if not rows_full:
                return [], prev_init
            prev_angle = [
                model.NewIntVar(
                    0, none_symbol, f"disorient_prev_angle_{panel}_{seg_label}_{i}"
                )
                for i in range(len(rows_full) + 1)
            ]
            model.Add(prev_angle[0] == prev_init)
            segment_violations = []
            for offset, r_full in enumerate(rows_full):
                r_idx = map_row(r_full)
                kept = active[r_idx][panel]
                angle_i = angle[r_idx]

                prev_has = model.NewBoolVar(
                    f"disorient_prev_has_{panel}_{seg_label}_{offset}"
                )
                model.Add(prev_angle[offset] != none_symbol).OnlyEnforceIf(prev_has)
                model.Add(prev_angle[offset] == none_symbol).OnlyEnforceIf(
                    prev_has.Not()
                )

                should_check = _bool_and(
                    model,
                    [prev_has, kept],
                    f"disorient_should_{panel}_{seg_label}_{offset}",
                )

                violation = model.NewBoolVar(
                    f"disorient_violation_{panel}_{seg_label}_{offset}"
                )
                model.Add(violation == 0).OnlyEnforceIf(should_check.Not())
                model.AddAllowedAssignments(
                    [prev_angle[offset], angle_i], bad_pairs
                ).OnlyEnforceIf([should_check, violation])
                model.AddAllowedAssignments(
                    [prev_angle[offset], angle_i], allowed_pairs
                ).OnlyEnforceIf([should_check, violation.Not()])
                segment_violations.append(violation)

                model.Add(prev_angle[offset + 1] == angle_i).OnlyEnforceIf(kept)
                model.Add(prev_angle[offset + 1] == prev_angle[offset]).OnlyEnforceIf(
                    kept.Not()
                )
            return segment_violations, prev_angle[len(rows_full)]

        for p in range(P):
            if band_k is None:
                seg_violations, _ = build_segment(
                    panel=p,
                    rows_full=list(range(R_full)),
                    prev_init=none_symbol,
                    seg_label="full",
                )
                violations.extend(seg_violations)
                continue

            k = int(band_k)
            if k <= 0 or R_full <= 0:
                continue
            top_end = min(k, R_full)
            bottom_start = max(R_full - k, 0)
            if bottom_start <= top_end:
                seg_violations, _ = build_segment(
                    panel=p,
                    rows_full=list(range(R_full)),
                    prev_init=none_symbol,
                    seg_label="band_all",
                )
                violations.extend(seg_violations)
                continue

            top_rows = list(range(0, top_end))
            bot_rows = list(range(bottom_start, R_full))
            seg_top, prev_end = build_segment(
                panel=p,
                rows_full=top_rows,
                prev_init=none_symbol,
                seg_label="top",
            )
            violations.extend(seg_top)

            mid_rows = list(range(top_end, bottom_start))
            if not mid_rows:
                mid_empty = None
            else:
                mid_empty = model.NewBoolVar(f"disorient_mid_empty_{p}")
                mid_sum = sum(active[map_row(r_full)][p] for r_full in mid_rows)
                model.Add(mid_sum == 0).OnlyEnforceIf(mid_empty)
                model.Add(mid_sum >= 1).OnlyEnforceIf(mid_empty.Not())

            prev_init_bot = model.NewIntVar(
                0, none_symbol, f"disorient_prev_init_bot_{p}"
            )
            if mid_empty is None:
                model.Add(prev_init_bot == prev_end)
            else:
                model.Add(prev_init_bot == prev_end).OnlyEnforceIf(mid_empty)
                model.Add(prev_init_bot == none_symbol).OnlyEnforceIf(mid_empty.Not())

            seg_bot, _ = build_segment(
                panel=p,
                rows_full=bot_rows,
                prev_init=prev_init_bot,
                seg_label="bot",
            )
            violations.extend(seg_bot)
        return violations

    def _allowed_pairs(self) -> Set[Tuple[int, int]]:
        cached = getattr(self, "_allowed_pairs_cache", None)
        if cached is not None:
            return cached

        params = self.config.params or {}
        max_delta = params.get("max_delta_deg", 45)
        try:
            max_delta = float(max_delta)
        except TypeError, ValueError:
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
                                raise ValueError(
                                    "DROP is not allowed in allowed_matrix"
                                )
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

        if bool(params.get("allow_pm45_adjacency", False)):
            plus_idx = ANGLE_INDEX["+45"]
            minus_idx = ANGLE_INDEX["-45"]
            allowed.add((plus_idx, minus_idx))
            allowed.add((minus_idx, plus_idx))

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
