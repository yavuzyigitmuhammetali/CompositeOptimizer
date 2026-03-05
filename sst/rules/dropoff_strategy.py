from __future__ import annotations

from enum import Enum
from typing import Dict, List, Optional, Sequence, Tuple

from ortools.sat.python import cp_model

from sst.model.helpers import _bool_and, _intvar_ub
from sst.rules.base import Rule
from sst.rules.dropoff_helpers import ensure_drop_events


class DropOffStrategyId(str, Enum):
    FAST = "FAST"
    SAWTOOTH = "SAWTOOTH"
    SAWTOOTH_ANGLE = "SAWTOOTH_ANGLE"
    SAWTOOTH_CROSS = "SAWTOOTH_CROSS"


DEFAULT_STRATEGY_ID = DropOffStrategyId.FAST

# Legacy strategies/aliases that existed before the FAST/SAWTOOTH simplification.
# Product requirement: map them deterministically to SAWTOOTH and emit a note.
_DEPRECATED_TO_SAWTOOTH = {
    "BALANCED",
    "BEST",
    "BEST_PROFILE",
    "BESTPROFILE",
    "BEST_UNIFORM",
    "MULTI_PANEL",
    "MULTIPANEL",
    "SURFACE_GUARD",
    "SURFACEGUARD",
    "DROP_AREA_BALANCE",
    "DROP_AREA",
    "DROPAREA",
    "SYMMETRIC_UNIFORM",
    "SYMMETRIC",
}

_MAX_INT64 = (1 << 63) - 1
_MAX_SAFE_OBJ = _MAX_INT64 - 1_000_000
_MAX_COEFF = 10**17
# OR-Tools may flag objective overflow below int64; keep an extra safety cap.
_MAX_OBJ_SOFT = (1 << 62) - 1_000_000


def _objective_limit() -> int:
    return max(1, min(_MAX_SAFE_OBJ, _MAX_OBJ_SOFT))


def _coerce_int(value, default: int) -> int:
    if isinstance(value, bool):
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _normalize_strategy_text(value: object) -> str:
    return str(value).strip().upper().replace("-", "_").replace(" ", "_")


def normalize_strategy_id(value) -> Tuple[DropOffStrategyId, str, str]:
    """
    Returns (strategy_id, status, normalized_text).

    status:
      - "default": value is None/empty -> FAST
      - "ok": FAST/SAWTOOTH
      - "deprecated": mapped legacy id -> SAWTOOTH
      - "unknown": unknown -> FAST
    """
    if value is None:
        return DEFAULT_STRATEGY_ID, "default", DEFAULT_STRATEGY_ID.value
    raw = str(value).strip()
    if not raw:
        return DEFAULT_STRATEGY_ID, "default", DEFAULT_STRATEGY_ID.value
    text = _normalize_strategy_text(raw)
    if text == DropOffStrategyId.FAST.value:
        return DropOffStrategyId.FAST, "ok", DropOffStrategyId.FAST.value
    if text in (DropOffStrategyId.SAWTOOTH.value, "SAW_TOOTH"):
        return DropOffStrategyId.SAWTOOTH, "ok", DropOffStrategyId.SAWTOOTH.value
    if text in (
        DropOffStrategyId.SAWTOOTH_ANGLE.value,
        "SAWTOOTHANGLE",
        "SAW_TOOTH_ANGLE",
        "ANGLE_SAWTOOTH",
        "ANGLESAWTOOTH",
    ):
        return (
            DropOffStrategyId.SAWTOOTH_ANGLE,
            "ok",
            DropOffStrategyId.SAWTOOTH_ANGLE.value,
        )
    if text in (
        DropOffStrategyId.SAWTOOTH_CROSS.value,
        "SAWTOOTHCROSS",
        "SAW_TOOTH_CROSS",
        "CROSS_SAWTOOTH",
        "CROSSSAWTOOTH",
    ):
        return (
            DropOffStrategyId.SAWTOOTH_CROSS,
            "ok",
            DropOffStrategyId.SAWTOOTH_CROSS.value,
        )
    if text in _DEPRECATED_TO_SAWTOOTH:
        return DropOffStrategyId.SAWTOOTH, "deprecated", text
    return DEFAULT_STRATEGY_ID, "unknown", text


def _objective_upper_bound(penalties: Sequence[Tuple[cp_model.IntVar, int]]) -> int:
    total = 0
    for var, weight in penalties:
        if weight <= 0:
            continue
        ub = _intvar_ub(var)
        # Conservative (bools stay tight at 1).
        if ub > 1:
            ub += 1
        total += weight * ub
    return total


def _ub_contrib(ub: int) -> int:
    # Mirror _objective_upper_bound()'s conservative ub handling (ub+1 when ub>1).
    return ub + 1 if ub > 1 else ub


def _scale_penalties(
    penalties: Sequence[Tuple[cp_model.IntVar, int]], scale_num: int, scale_den: int
) -> List[Tuple[cp_model.IntVar, int]]:
    if scale_den <= 0 or scale_num <= 0:
        return [(var, 0) for var, _ in penalties]
    scaled: List[Tuple[cp_model.IntVar, int]] = []
    for var, weight in penalties:
        if weight <= 0:
            scaled.append((var, 0))
            continue
        scaled.append((var, (weight * scale_num) // scale_den))
    return scaled


class DropOffStrategyRule(Rule):
    name = "DropOffStrategy"
    supports_hard = False

    def add_soft(self, model: cp_model.CpModel, vars, data):
        params: Dict[str, object] = dict(self.config.params or {})
        self.notes: List[str] = []

        # Strategy precedence: config.strategy_id (top-level) overrides params.strategy_id (legacy).
        top_raw = getattr(self.config, "strategy_id_raw", None)
        if top_raw is None:
            top_raw = getattr(self.config, "strategy_id", None)
        legacy_raw = getattr(self.config, "strategy_id_params_raw", None)
        if legacy_raw is None:
            legacy_raw = params.get("strategy_id")

        if top_raw is not None and legacy_raw is not None:
            top_text = _normalize_strategy_text(top_raw) if str(top_raw).strip() else ""
            legacy_text = (
                _normalize_strategy_text(legacy_raw) if str(legacy_raw).strip() else ""
            )
            if top_text and legacy_text and top_text != legacy_text:
                self.notes.append(
                    f"drop_off.strategy_id overrides drop_off.params.strategy_id ({top_raw} overrides {legacy_raw})."
                )

        strategy_raw = top_raw if top_raw is not None else legacy_raw
        strategy_id, strategy_status, _ = normalize_strategy_id(strategy_raw)
        if strategy_status == "deprecated":
            self.notes.append(
                f"Drop-off strategy {strategy_raw} is deprecated; mapped to {DropOffStrategyId.SAWTOOTH.value}."
            )
        elif strategy_status == "unknown" and strategy_raw is not None:
            self.notes.append(
                f"Unknown drop-off strategy '{strategy_raw}'; using {DropOffStrategyId.FAST.value}."
            )

        base_weight_raw = _coerce_int(self.config.weight, 1)
        base_weight = base_weight_raw
        self.strategy_id_raw = strategy_raw
        self.strategy_id = strategy_id.value
        self.strategy_id_normalized = strategy_id.value
        self.base_weight_raw = base_weight_raw

        if base_weight <= 0:
            self.base_weight_effective = 0
            self.package_terms = 0
            self.surface_terms = 0
            self.sawtooth_terms = 0
            self.angle_sawtooth_terms = 0
            self.cross_boundary_terms = 0
            self.notes.append("Drop-off disabled: base weight <= 0.")
            return []

        R = int(data.get("R_full", data.get("R", 0)))
        P = int(data.get("P", 0))
        if R <= 0 or P <= 1:
            self.base_weight_effective = 0
            self.package_terms = 0
            self.surface_terms = 0
            self.sawtooth_terms = 0
            self.angle_sawtooth_terms = 0
            self.cross_boundary_terms = 0
            return []

        # Params: surface_guard_rows (optional; UI uses default) and SAWTOOTH weights.
        surface_guard_rows = _coerce_int(params.get("surface_guard_rows", 2), 2)
        max_surface = max(0, R // 4)
        surface_guard_rows = max(0, min(surface_guard_rows, max_surface))

        # SAWTOOTH-only weights (multiplied by base_weight). UI only exposes these when SAWTOOTH.
        valley_count_weight = max(0, _coerce_int(params.get("valley_count_weight", 1), 1))
        valley_depth_weight = max(0, _coerce_int(params.get("valley_depth_weight", 1), 1))
        # SAWTOOTH_ANGLE: secondary "same-angle valleys" (tie-breaker-like) weights.
        angle_valley_count_weight = max(
            0, _coerce_int(params.get("angle_valley_count_weight", 1), 1)
        )
        angle_valley_depth_weight = max(
            0, _coerce_int(params.get("angle_valley_depth_weight", 1), 1)
        )
        # SAWTOOTH_CROSS: cross-boundary per-angle penalty weight.
        cross_boundary_weight = max(
            0, _coerce_int(params.get("cross_boundary_weight", 1), 1)
        )

        T = data.get("T", [0] * P)
        td = [max(0, int(T[b]) - int(T[b + 1])) for b in range(P - 1)]

        # Conservative pre-scale based on term upper bounds; avoids MODEL_INVALID on extreme weights.
        package_count = sum((R - 1) for b in range(P - 1) if td[b] > 1)
        surface_count = 0
        if surface_guard_rows > 0:
            surface_count = sum((2 * surface_guard_rows) for b in range(P - 1) if td[b] > 0)

        # SAWTOOTH: maximize valley count (primary) and valley depth (secondary) across boundaries.
        saw_bound_sum = 0
        if strategy_id in (DropOffStrategyId.SAWTOOTH, DropOffStrategyId.SAWTOOTH_ANGLE, DropOffStrategyId.SAWTOOTH_CROSS) and P >= 4:
            slots = 0
            depth_ub_total = 0
            for b in range(1, P - 2):
                if td[b - 1] == 0 or td[b] == 0 or td[b + 1] == 0:
                    continue
                slots += 1
                # left_ub + right_ub
                depth_ub_total += (R - 1) * td[b] * (td[b - 1] + td[b + 1])
            saw_bound_sum = valley_count_weight * _ub_contrib(slots) + valley_depth_weight * _ub_contrib(
                depth_ub_total
            )

        # SAWTOOTH_ANGLE: same valley idea, but per-angle. Bounds derived from targets deltas.
        angle_saw_bound_sum = 0
        if strategy_id == DropOffStrategyId.SAWTOOTH_ANGLE and P >= 4:
            targets = data.get("targets")
            if isinstance(targets, list) and len(targets) == P:
                slots = 0
                depth_ub_total = 0
                for b in range(1, P - 2):
                    for a in range(4):
                        td_prev = int(targets[b - 1][a]) - int(targets[b][a])
                        td_cur = int(targets[b][a]) - int(targets[b + 1][a])
                        td_next = int(targets[b + 1][a]) - int(targets[b + 2][a])
                        if td_prev <= 0 or td_cur <= 0 or td_next <= 0:
                            continue
                        slots += 1
                        depth_ub_total += (R - 1) * td_cur * (td_prev + td_next)
                angle_saw_bound_sum = angle_valley_count_weight * _ub_contrib(slots) + angle_valley_depth_weight * _ub_contrib(
                    depth_ub_total
                )

        # SAWTOOTH_CROSS: cross-boundary same-angle adjacent-row penalty bound.
        cross_bound_sum = 0
        if strategy_id == DropOffStrategyId.SAWTOOTH_CROSS and P >= 3:
            for b in range(P - 2):
                if td[b] > 0 and td[b + 1] > 0:
                    cross_bound_sum += 2 * min(td[b], td[b + 1])
            cross_bound_sum *= cross_boundary_weight

        bound_sum = package_count + surface_count + saw_bound_sum + angle_saw_bound_sum + cross_bound_sum
        if bound_sum > 0:
            max_base = _objective_limit() // bound_sum
            if max_base < base_weight:
                self.notes.append(
                    f"Drop-off weight scaled from {base_weight} to {max_base} to avoid objective overflow."
                )
                base_weight = max_base

        # Coefficient cap (weights are base_weight * multiplier). Keep all resulting coefficients <= _MAX_COEFF.
        max_mult = 1
        if strategy_id in (DropOffStrategyId.SAWTOOTH, DropOffStrategyId.SAWTOOTH_ANGLE, DropOffStrategyId.SAWTOOTH_CROSS):
            max_mult = max(1, valley_count_weight, valley_depth_weight)
        if strategy_id == DropOffStrategyId.SAWTOOTH_ANGLE:
            max_mult = max(max_mult, angle_valley_count_weight, angle_valley_depth_weight)
        if strategy_id == DropOffStrategyId.SAWTOOTH_CROSS:
            max_mult = max(max_mult, cross_boundary_weight)
        max_base_coeff = _MAX_COEFF // max_mult
        if base_weight > max_base_coeff:
            self.notes.append(
                f"Drop-off weight scaled from {base_weight} to {max_base_coeff} to keep coefficients in range."
            )
            base_weight = max_base_coeff

        if base_weight <= 0:
            self.base_weight_effective = 0
            self.package_terms = 0
            self.surface_terms = 0
            self.sawtooth_terms = 0
            self.angle_sawtooth_terms = 0
            self.cross_boundary_terms = 0
            self.notes.append("Drop-off disabled: scaling/caps reduced base weight to 0.")
            return []

        drop_event = ensure_drop_events(model, vars, data)  # [r_full][b]
        D_by_b = [[drop_event[r][b] for r in range(R)] for b in range(P - 1)]

        penalties: List[Tuple[cp_model.IntVar, int]] = []
        package_terms: List[Tuple[cp_model.IntVar, int]] = []
        surface_terms: List[Tuple[cp_model.IntVar, int]] = []
        saw_terms: List[Tuple[cp_model.IntVar, int]] = []
        angle_saw_terms: List[Tuple[cp_model.IntVar, int]] = []

        # 1) Anti-packaging
        for b in range(P - 1):
            if td[b] <= 1:
                continue
            drops = D_by_b[b]
            for r in range(R - 1):
                pkg = _bool_and(model, [drops[r], drops[r + 1]], f"drop_pkg_{b}_{r}")
                package_terms.append((pkg, base_weight))

        # 2) Optional surface guard
        if surface_guard_rows > 0:
            surface_indices = list(range(surface_guard_rows)) + list(
                range(R - surface_guard_rows, R)
            )
            for b in range(P - 1):
                if td[b] == 0:
                    continue
                drops = D_by_b[b]
                for r in surface_indices:
                    surface_terms.append((drops[r], base_weight))

        # 3) SAWTOOTH: maximize valleys (local minima) in drop-front mean depth across boundaries.
        if strategy_id in (DropOffStrategyId.SAWTOOTH, DropOffStrategyId.SAWTOOTH_ANGLE, DropOffStrategyId.SAWTOOTH_CROSS) and P >= 4:
            sum_idx: List[Optional[cp_model.IntVar]] = [None] * (P - 1)
            for b in range(P - 1):
                if td[b] == 0:
                    continue
                ub = (R - 1) * td[b]
                var_sum = model.NewIntVar(0, ub, f"drop_sum_idx_{b}")
                model.Add(
                    var_sum == sum(r * D_by_b[b][r] for r in range(R))
                )
                sum_idx[b] = var_sum

            valley_bools: List[cp_model.BoolVar] = []
            valley_depth_vars: List[cp_model.IntVar] = []
            depth_ub_total = 0
            for b in range(1, P - 2):
                if td[b - 1] == 0 or td[b] == 0 or td[b + 1] == 0:
                    continue
                valley = model.NewBoolVar(f"drop_valley_{b}")
                # Strict mean comparisons via cross-multiplying (no division).
                model.Add(sum_idx[b] * td[b - 1] + 1 <= sum_idx[b - 1] * td[b]).OnlyEnforceIf(
                    valley
                )
                model.Add(sum_idx[b] * td[b + 1] + 1 <= sum_idx[b + 1] * td[b]).OnlyEnforceIf(
                    valley
                )

                left_ub = (R - 1) * td[b - 1] * td[b]
                right_ub = (R - 1) * td[b + 1] * td[b]
                left_depth = model.NewIntVar(0, left_ub, f"drop_valley_left_{b}")
                right_depth = model.NewIntVar(0, right_ub, f"drop_valley_right_{b}")
                model.Add(
                    left_depth == sum_idx[b - 1] * td[b] - sum_idx[b] * td[b - 1]
                ).OnlyEnforceIf(valley)
                model.Add(left_depth == 0).OnlyEnforceIf(valley.Not())
                model.Add(
                    right_depth == sum_idx[b + 1] * td[b] - sum_idx[b] * td[b + 1]
                ).OnlyEnforceIf(valley)
                model.Add(right_depth == 0).OnlyEnforceIf(valley.Not())

                valley_depth = model.NewIntVar(0, left_ub + right_ub, f"drop_valley_depth_{b}")
                model.Add(valley_depth == left_depth + right_depth)

                valley_bools.append(valley)
                valley_depth_vars.append(valley_depth)
                depth_ub_total += left_ub + right_ub

            slots = len(valley_bools)
            if slots > 0:
                valley_count = model.NewIntVar(0, slots, "drop_valley_count")
                model.Add(valley_count == sum(valley_bools))
                pen_count = model.NewIntVar(0, slots, "drop_valley_pen_count")
                model.Add(pen_count == slots - valley_count)

                valley_depth_total = model.NewIntVar(0, depth_ub_total, "drop_valley_depth_total")
                model.Add(valley_depth_total == sum(valley_depth_vars))
                pen_depth = model.NewIntVar(0, depth_ub_total, "drop_valley_pen_depth")
                model.Add(pen_depth == depth_ub_total - valley_depth_total)

                w_count = base_weight * valley_count_weight
                w_depth = base_weight * valley_depth_weight
                if w_count > 0:
                    saw_terms.append((pen_count, w_count))
                if w_depth > 0:
                    saw_terms.append((pen_depth, w_depth))

        # 4) SAWTOOTH_ANGLE: same valley concept, but within each angle individually.
        if strategy_id == DropOffStrategyId.SAWTOOTH_ANGLE and P >= 4:
            targets = data.get("targets")
            if isinstance(targets, list) and len(targets) == P:
                from sst.rules.dropoff_helpers import ensure_drop_event_angles

                drop_event_angle = ensure_drop_event_angles(model, vars, data)  # [r_full][b][a]

                # Precompute per-boundary, per-angle drop counts from targets deltas.
                td_a = [
                    [
                        max(0, int(targets[b][a]) - int(targets[b + 1][a]))
                        for a in range(4)
                    ]
                    for b in range(P - 1)
                ]

                sum_idx_a: List[List[Optional[cp_model.IntVar]]] = [
                    [None for _ in range(4)] for _ in range(P - 1)
                ]
                for b in range(P - 1):
                    for a in range(4):
                        if td_a[b][a] == 0:
                            continue
                        ub = (R - 1) * td_a[b][a]
                        var_sum = model.NewIntVar(0, ub, f"drop_sum_idx_a{a}_{b}")
                        model.Add(
                            var_sum
                            == sum(r * drop_event_angle[r][b][a] for r in range(R))
                        )
                        sum_idx_a[b][a] = var_sum

                valley_bools: List[cp_model.BoolVar] = []
                valley_depth_vars: List[cp_model.IntVar] = []
                depth_ub_total = 0
                for b in range(1, P - 2):
                    for a in range(4):
                        td_prev = td_a[b - 1][a]
                        td_cur = td_a[b][a]
                        td_next = td_a[b + 1][a]
                        if td_prev == 0 or td_cur == 0 or td_next == 0:
                            continue
                        valley = model.NewBoolVar(f"drop_valley_a{a}_{b}")
                        model.Add(
                            sum_idx_a[b][a] * td_prev + 1
                            <= sum_idx_a[b - 1][a] * td_cur
                        ).OnlyEnforceIf(valley)
                        model.Add(
                            sum_idx_a[b][a] * td_next + 1
                            <= sum_idx_a[b + 1][a] * td_cur
                        ).OnlyEnforceIf(valley)

                        left_ub = (R - 1) * td_prev * td_cur
                        right_ub = (R - 1) * td_next * td_cur
                        left_depth = model.NewIntVar(0, left_ub, f"drop_valley_left_a{a}_{b}")
                        right_depth = model.NewIntVar(0, right_ub, f"drop_valley_right_a{a}_{b}")
                        model.Add(
                            left_depth
                            == sum_idx_a[b - 1][a] * td_cur - sum_idx_a[b][a] * td_prev
                        ).OnlyEnforceIf(valley)
                        model.Add(left_depth == 0).OnlyEnforceIf(valley.Not())
                        model.Add(
                            right_depth
                            == sum_idx_a[b + 1][a] * td_cur - sum_idx_a[b][a] * td_next
                        ).OnlyEnforceIf(valley)
                        model.Add(right_depth == 0).OnlyEnforceIf(valley.Not())

                        valley_depth = model.NewIntVar(
                            0, left_ub + right_ub, f"drop_valley_depth_a{a}_{b}"
                        )
                        model.Add(valley_depth == left_depth + right_depth)

                        valley_bools.append(valley)
                        valley_depth_vars.append(valley_depth)
                        depth_ub_total += left_ub + right_ub

                slots = len(valley_bools)
                if slots > 0:
                    valley_count = model.NewIntVar(0, slots, "drop_valley_angle_count")
                    model.Add(valley_count == sum(valley_bools))
                    pen_count = model.NewIntVar(0, slots, "drop_valley_angle_pen_count")
                    model.Add(pen_count == slots - valley_count)

                    valley_depth_total = model.NewIntVar(
                        0, depth_ub_total, "drop_valley_angle_depth_total"
                    )
                    model.Add(valley_depth_total == sum(valley_depth_vars))
                    pen_depth = model.NewIntVar(
                        0, depth_ub_total, "drop_valley_angle_pen_depth"
                    )
                    model.Add(pen_depth == depth_ub_total - valley_depth_total)

                    # Keep angle objective as a secondary preference by default.
                    w_count = base_weight * angle_valley_count_weight
                    w_depth = base_weight * angle_valley_depth_weight
                    if w_count > 0:
                        angle_saw_terms.append((pen_count, w_count))
                    if w_depth > 0:
                        angle_saw_terms.append((pen_depth, w_depth))

        # 5) SAWTOOTH_CROSS: cross-boundary same-angle anti-packaging.
        cross_terms: List[Tuple[cp_model.IntVar, int]] = []
        if strategy_id == DropOffStrategyId.SAWTOOTH_CROSS and P >= 3:
            angle_is = vars.get("angle_is")
            if angle_is is not None:
                row_map = data.get("row_map_full_to_model", list(range(R)))
                w_cross = base_weight * cross_boundary_weight
                if w_cross > 0:
                    for b in range(P - 2):
                        if td[b] == 0 or td[b + 1] == 0:
                            continue
                        for r in range(R - 1):
                            r_m = row_map[r]
                            r1_m = row_map[r + 1]
                            for a in range(4):
                                fwd = _bool_and(
                                    model,
                                    [drop_event[r][b], angle_is[r_m][a],
                                     drop_event[r + 1][b + 1], angle_is[r1_m][a]],
                                    f"xpkg_f_{r}_{b}_{a}",
                                )
                                cross_terms.append((fwd, w_cross))
                                bwd = _bool_and(
                                    model,
                                    [drop_event[r + 1][b], angle_is[r1_m][a],
                                     drop_event[r][b + 1], angle_is[r_m][a]],
                                    f"xpkg_b_{r}_{b}_{a}",
                                )
                                cross_terms.append((bwd, w_cross))

        penalties.extend(package_terms)
        penalties.extend(surface_terms)
        penalties.extend(saw_terms)
        penalties.extend(angle_saw_terms)
        penalties.extend(cross_terms)

        # Final safety scaling against OR-Tools objective validation.
        max_obj = _objective_upper_bound(penalties)
        if max_obj > _objective_limit():
            scale_num = _objective_limit()
            scale_den = max_obj
            penalties = _scale_penalties(penalties, scale_num, scale_den)
            package_terms = _scale_penalties(package_terms, scale_num, scale_den)
            surface_terms = _scale_penalties(surface_terms, scale_num, scale_den)
            saw_terms = _scale_penalties(saw_terms, scale_num, scale_den)
            angle_saw_terms = _scale_penalties(angle_saw_terms, scale_num, scale_den)
            cross_terms = _scale_penalties(cross_terms, scale_num, scale_den)
            # Record a single representative "effective" weight for reporting.
            base_weight = max((w for _, w in penalties), default=0)
            self.notes.append("Drop-off weights scaled to avoid objective overflow.")

        self.base_weight_effective = base_weight
        self.package_terms = len(package_terms)
        self.surface_terms = len(surface_terms)
        self.sawtooth_terms = len(saw_terms)
        self.angle_sawtooth_terms = len(angle_saw_terms)
        self.cross_boundary_terms = len(cross_terms)
        return penalties

    def apply_hard(self, model: cp_model.CpModel, vars, data, assumption=None) -> None:
        return None


__all__ = [
    "DropOffStrategyId",
    "DropOffStrategyRule",
    "DEFAULT_STRATEGY_ID",
    "normalize_strategy_id",
]
