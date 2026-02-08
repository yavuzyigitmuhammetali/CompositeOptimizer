from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence, Tuple

from sst.model.types import (
    ANGLE_INDEX,
    ANGLE_STRINGS,
    CountsSemantics,
    normalize_counts_semantics,
)
from sst.rules.balance import BalanceRule
from sst.rules.dropoff_pairing import DropOffPairingRule
from sst.rules.external_plies import ExternalPliesRule
from sst.rules.no_near_midplane_drop import NoNearMidplaneDropRule, protected_full_rows
from sst.rules.no_surface_drop import NoSurfaceDropRule
from sst.rules.base import _normalize_angle_value, _pct_to_fraction
from sst.rules.orientation_percentage import OrientationPercentageRule
from sst.rules.symmetry import SymmetryRule


_ORIENTATION_GROUPS = ("0", "+/-45", "90")


def _normalize_orientation_group_key(value: object) -> str:
    if value is None:
        raise ValueError("special_max_pct keys must not be null")
    if isinstance(value, bool):
        raise ValueError("special_max_pct keys must not be bool")
    if isinstance(value, (int, float)):
        raw = int(value)
        if raw in (0, 90, 45, -45):
            if raw == 0:
                return "0"
            if raw == 90:
                return "90"
            return "+/-45"
        if raw in (0, 1, 2, 3):
            if raw == 0:
                return "0"
            if raw == 1:
                return "90"
            return "+/-45"
        raise ValueError(f"Unknown special_max_pct key: {value}")
    text = str(value).strip().upper()
    if text in ("0", "0°"):
        return "0"
    if text in ("90", "90°"):
        return "90"
    if text in (
        "+/-45",
        "+/-45°",
        "±45",
        "±45°",
        "+45/-45",
        "-45/+45",
        "45+(-45)",
        "(45+(-45))",
        "PM45",
        "+45",
        "-45",
        "45",
        "+45°",
        "-45°",
        "45°",
    ):
        return "+/-45"
    raise ValueError(f"Unknown special_max_pct key: {value}")


class InputValidator:
    @staticmethod
    def _normalize_targets(
        targets: Optional[Sequence[object]], panel_count: int
    ) -> List[List[int]]:
        if targets is None:
            return [[0, 0, 0, 0] for _ in range(panel_count)]
        if len(targets) != panel_count:
            raise ValueError("targets length must match panel count")
        normalized = []
        for entry in targets:
            if isinstance(entry, dict):
                counts = [0, 0, 0, 0]
                for key, val in entry.items():
                    idx = _normalize_angle_value(key)
                    if idx is None:
                        raise ValueError("DROP not allowed in targets")
                    counts[idx] = int(val)
                normalized.append(counts)
            else:
                if len(entry) != 4:
                    raise ValueError("targets entries must have 4 values")
                normalized.append([int(v) for v in entry])
        return normalized

    @staticmethod
    def validate_feasibility(
        T: Sequence[int],
        locks: Optional[Dict[Tuple[int, int], object]] = None,
        targets: Optional[Sequence[object]] = None,
        rules: Optional[Sequence[object]] = None,
        counts_semantics: Optional[object] = None,
    ) -> List[str]:
        errors: List[str] = []
        locks = locks or {}
        rules = rules or []
        counts_semantics = normalize_counts_semantics(counts_semantics)
        T_list = [int(v) for v in T]
        P = len(T_list)
        if P == 0 and locks:
            errors.append("Locks provided but no panels defined.")
        for p in range(P - 1):
            if T_list[p] < T_list[p + 1]:
                errors.append(
                    f"Panel ordering invalid: T[{p}]={T_list[p]} < T[{p + 1}]={T_list[p + 1]}."
                )
        for p, t in enumerate(T_list):
            if t < 0:
                errors.append(f"Panel {p} has negative ply count {t}.")
        R_full = max(T_list) if T_list else 0
        try:
            if targets is None and counts_semantics == CountsSemantics.EXACT:
                raise ValueError("targets are required for exact-count Basic Mode.")
            norm_targets = InputValidator._normalize_targets(targets, P)
        except ValueError as exc:
            errors.append(str(exc))
            norm_targets = [[0, 0, 0, 0] for _ in range(P)]

        symmetry_hard = any(
            isinstance(rule, SymmetryRule)
            and rule.config.enabled
            and rule.config.mode.upper() == "HARD"
            for rule in rules
        )

        explicit_locks: Dict[Tuple[int, int], Optional[int]] = {}

        for (r, p), value in locks.items():
            if p < 0 or p >= P:
                errors.append(f"Lock index out of bounds ({r},{p}).")
                continue
            if r < 0 or r >= R_full:
                errors.append(f"Lock row out of bounds ({r},{p}).")
                continue
            try:
                idx = _normalize_angle_value(value)
            except ValueError as exc:
                errors.append(str(exc))
                continue
            explicit_locks[(r, p)] = idx

        effective_locks: Dict[Tuple[int, int], Optional[int]] = {}
        if symmetry_hard and R_full:
            for p in range(P):
                for r in range(R_full):
                    mirror = R_full - 1 - r
                    if r > mirror:
                        continue
                    has_r = (r, p) in explicit_locks
                    has_m = (mirror, p) in explicit_locks
                    if not has_r and not has_m:
                        continue
                    val_r = explicit_locks.get((r, p))
                    val_m = explicit_locks.get((mirror, p))
                    if has_r and has_m and val_r != val_m:
                        errors.append(
                            f"Symmetry conflict at panel {p} rows {r}/{mirror}."
                        )
                        continue
                    val = val_r if has_r else val_m
                    effective_locks[(r, p)] = val
                    effective_locks[(mirror, p)] = val
        else:
            effective_locks = dict(explicit_locks)

        locked_active = [0] * P
        locked_drop = [0] * P
        locked_counts = [[0, 0, 0, 0] for _ in range(P)]
        for (r, p), idx in effective_locks.items():
            if idx is None:
                locked_drop[p] += 1
            else:
                locked_active[p] += 1
                locked_counts[p][idx] += 1

        min_drop_panel = [None] * R_full
        for r in range(R_full):
            for p in range(P):
                if (r, p) in effective_locks and effective_locks[(r, p)] is None:
                    min_drop_panel[r] = p
                    break

        for p in range(P):
            if locked_active[p] > T_list[p]:
                errors.append(
                    f"Panel {p} has {locked_active[p]} locked plies but T={T_list[p]}."
                )
            forced_drop = sum(
                1
                for r in range(R_full)
                if min_drop_panel[r] is not None and min_drop_panel[r] <= p
            )
            remaining_active_capacity = R_full - forced_drop
            if remaining_active_capacity < T_list[p]:
                errors.append(
                    f"Panel {p} has only {remaining_active_capacity} available slots but T={T_list[p]}."
                )
            target_sum = sum(norm_targets[p])
            if counts_semantics == CountsSemantics.EXACT:
                if target_sum != T_list[p]:
                    errors.append(
                        f"Panel {p} targets sum {target_sum} must equal T={T_list[p]} under exact counts."
                    )
            else:
                if target_sum > T_list[p]:
                    errors.append(
                        f"Panel {p} targets sum {target_sum} exceeds T={T_list[p]}."
                    )
            for a, target in enumerate(norm_targets[p]):
                if target < 0:
                    errors.append(
                        f"Panel {p} target {ANGLE_STRINGS[a]} is negative ({target})."
                    )
                    continue
                if counts_semantics == CountsSemantics.EXACT:
                    if target < locked_counts[p][a]:
                        errors.append(
                            "Panel "
                            f"{p} target {ANGLE_STRINGS[a]}={target} below locked count "
                            f"{locked_counts[p][a]}."
                        )
                elif target > 0 and target < locked_counts[p][a]:
                    errors.append(
                        "Panel "
                        f"{p} target {ANGLE_STRINGS[a]}={target} below locked count "
                        f"{locked_counts[p][a]}."
                    )

        for (r, p), idx in effective_locks.items():
            if idx is None:
                continue
            drop_at = min_drop_panel[r]
            if drop_at is not None and drop_at < p:
                errors.append(
                    f"Monotonicity conflict at row {r}: DROP locked at panel {drop_at} but angle locked at panel {p}."
                )

        if symmetry_hard and R_full:
            idx0 = ANGLE_INDEX["0"]
            idx90 = ANGLE_INDEX["90"]
            idx_plus = ANGLE_INDEX["+45"]
            idx_minus = ANGLE_INDEX["-45"]
            if R_full % 2 == 0:
                for p, t in enumerate(T_list):
                    if t % 2 != 0:
                        errors.append(
                            f"Panel {p} has odd T={t} but hard symmetry requires even T when R={R_full}."
                        )
                    if counts_semantics == CountsSemantics.EXACT:
                        for a, target in enumerate(norm_targets[p]):
                            if target % 2 != 0:
                                errors.append(
                                    f"Panel {p} target {ANGLE_STRINGS[a]}={target} must be even under hard symmetry."
                                )
            else:
                mid = R_full // 2
                odd_midplane = []
                for p, t in enumerate(T_list):
                    if counts_semantics == CountsSemantics.EXACT:
                        target_plus = norm_targets[p][idx_plus]
                        target_minus = norm_targets[p][idx_minus]
                        if target_plus % 2 != 0:
                            errors.append(
                                f"Panel {p} target +45={target_plus} must be even under hard symmetry."
                            )
                        if target_minus % 2 != 0:
                            errors.append(
                                f"Panel {p} target -45={target_minus} must be even under hard symmetry."
                            )
                        zero_odd = norm_targets[p][idx0] % 2 != 0
                        ninety_odd = norm_targets[p][idx90] % 2 != 0
                        if zero_odd and ninety_odd:
                            errors.append(
                                f"Panel {p} has odd counts for both 0 and 90 under hard symmetry."
                            )
                        if t % 2 != 0:
                            if zero_odd == ninety_odd:
                                errors.append(
                                    f"Panel {p} has odd T={t} but no unique mid-plane angle."
                                )
                            else:
                                odd_midplane.append(
                                    (p, "0" if zero_odd else "90")
                                )
                        elif zero_odd or ninety_odd:
                            errors.append(
                                f"Panel {p} has even T={t} but odd 0/90 count under hard symmetry."
                            )
                    if (mid, p) in effective_locks:
                        idx = effective_locks[(mid, p)]
                        if idx is None and t % 2 != 0:
                            errors.append(
                                f"Panel {p} has odd T={t} but mid-plane row locked DROP."
                            )
                        if idx is not None and t % 2 == 0:
                            errors.append(
                                f"Panel {p} has even T={t} but mid-plane row locked active."
                            )
                        if (
                            counts_semantics == CountsSemantics.EXACT
                            and t % 2 != 0
                            and idx is not None
                        ):
                            required = None
                            if norm_targets[p][idx0] % 2 != 0:
                                required = idx0
                            elif norm_targets[p][idx90] % 2 != 0:
                                required = idx90
                            if required is not None and idx != required:
                                errors.append(
                                    "Panel "
                                    f"{p} mid-plane lock {ANGLE_STRINGS[idx]} "
                                    f"conflicts with required mid-plane {ANGLE_STRINGS[required]}."
                                )
                if counts_semantics == CountsSemantics.EXACT and odd_midplane:
                    mid_angles = {angle for _, angle in odd_midplane}
                    if len(mid_angles) > 1:
                        detail = ", ".join(
                            f"panel {panel}->{angle}" for panel, angle in odd_midplane
                        )
                        errors.append(
                            "Hard symmetry requires consistent mid-plane angle across odd panels: "
                            f"{detail}."
                        )

        balance_hard = any(
            isinstance(rule, BalanceRule)
            and rule.config.enabled
            and rule.config.mode.upper() == "HARD"
            for rule in rules
        )
        if balance_hard:
            plus_idx = ANGLE_INDEX["+45"]
            minus_idx = ANGLE_INDEX["-45"]
            if counts_semantics == CountsSemantics.EXACT:
                for p in range(P):
                    target_plus = norm_targets[p][plus_idx]
                    target_minus = norm_targets[p][minus_idx]
                    if target_plus != target_minus:
                        errors.append(
                            f"Panel {p} balance targets mismatch: +45={target_plus}, -45={target_minus}."
                        )
            else:
                for p in range(P):
                    target_plus = norm_targets[p][plus_idx]
                    target_minus = norm_targets[p][minus_idx]
                    if target_plus > 0 and target_minus > 0:
                        if target_plus != target_minus:
                            errors.append(
                                f"Panel {p} balance targets mismatch: +45={target_plus}, -45={target_minus}."
                            )
                            continue
                    min_counts = []
                    for a in range(4):
                        target = norm_targets[p][a]
                        if target > 0:
                            min_counts.append(target)
                        else:
                            min_counts.append(locked_counts[p][a])
                    fixed_min_total = sum(min_counts)
                    if fixed_min_total > T_list[p]:
                        errors.append(
                            f"Panel {p} minimum counts {fixed_min_total} exceed T={T_list[p]}."
                        )
                        continue
                    remaining = T_list[p] - fixed_min_total
                    locked_plus = locked_counts[p][plus_idx]
                    locked_minus = locked_counts[p][minus_idx]
                    if target_plus > 0 and target_minus == 0:
                        min_minus = locked_minus
                        max_minus = locked_minus + remaining
                        if target_plus < min_minus or target_plus > max_minus:
                            errors.append(
                                f"Panel {p} balance impossible: -45 cannot reach +45 target {target_plus}."
                            )
                    elif target_minus > 0 and target_plus == 0:
                        min_plus = locked_plus
                        max_plus = locked_plus + remaining
                        if target_minus < min_plus or target_minus > max_plus:
                            errors.append(
                                f"Panel {p} balance impossible: +45 cannot reach -45 target {target_minus}."
                            )
                    elif target_plus == 0 and target_minus == 0:
                        if abs(locked_plus - locked_minus) > remaining:
                            errors.append(
                                f"Panel {p} balance impossible with locked counts +45={locked_plus}, -45={locked_minus}."
                            )
                        fixed_zero = norm_targets[p][ANGLE_INDEX["0"]]
                        fixed_ninety = norm_targets[p][ANGLE_INDEX["90"]]
                        if fixed_zero > 0 and fixed_ninety > 0:
                            total_pm = T_list[p] - fixed_zero - fixed_ninety
                            if total_pm % 2 != 0:
                                errors.append(
                                    f"Panel {p} balance impossible: remaining +/-45 count {total_pm} is odd."
                                )
                            elif total_pm // 2 < max(locked_plus, locked_minus):
                                errors.append(
                                    f"Panel {p} balance impossible: remaining +/-45 count {total_pm} below locked counts."
                                )

        for rule in rules:
            if not isinstance(rule, ExternalPliesRule):
                continue
            if not rule.config.enabled:
                continue
            try:
                n_surface = int(rule.config.params.get("n_surface_plies", 2))
            except (TypeError, ValueError):
                errors.append("ExternalPlies n_surface_plies must be an integer.")
                continue
            if n_surface != 2:
                errors.append("ExternalPlies requires n_surface_plies=2.")
            for p, t in enumerate(T_list):
                if t < 2:
                    errors.append(
                        "ExternalPlies requires at least 2 plies per panel. "
                        f"Panel {p} has T={t}."
                    )
            allowed_orders = rule.config.params.get("allowed_orders")
            if allowed_orders is not None:
                if isinstance(allowed_orders, str):
                    allowed_orders = [allowed_orders]
                if not isinstance(allowed_orders, (list, tuple)) or not allowed_orders:
                    errors.append("ExternalPlies allowed_orders must be a non-empty list.")
                else:
                    valid = {"+45/-45", "-45/+45"}
                    if not any(str(val).strip() in valid for val in allowed_orders):
                        errors.append("ExternalPlies allowed_orders must include +45/-45 or -45/+45.")
            else:
                has_pm = "order_plus_minus" in rule.config.params
                has_mp = "order_minus_plus" in rule.config.params
                if has_pm or has_mp:
                    allow_pm = bool(rule.config.params.get("order_plus_minus", False))
                    allow_mp = bool(rule.config.params.get("order_minus_plus", False))
                    if not (allow_pm or allow_mp):
                        errors.append(
                            "ExternalPlies requires at least one allowed order (+45/-45 or -45/+45)."
                        )
            legacy_allowed = rule.config.params.get("allowed_surface_angles")
            if legacy_allowed is not None:
                if not isinstance(legacy_allowed, (list, tuple)) or not legacy_allowed:
                    errors.append("ExternalPlies allowed_surface_angles must be a non-empty list.")
                else:
                    for value in legacy_allowed:
                        try:
                            idx = _normalize_angle_value(value)
                        except ValueError as exc:
                            errors.append(str(exc))
                            continue
                        if idx in (ANGLE_INDEX["0"], ANGLE_INDEX["90"]):
                            errors.append("ExternalPlies does not allow 0/90 in allowed_surface_angles.")
            if rule.config.params.get("forbid_surface_0_90") is False:
                errors.append("ExternalPlies does not allow forbid_surface_0_90=false.")

        for rule in rules:
            if not isinstance(rule, NoSurfaceDropRule):
                continue
            if not rule.config.enabled:
                continue
            if rule.config.mode.upper() != "HARD":
                continue
            try:
                n_surface = int(rule.config.params.get("n_surface", 1))
            except (TypeError, ValueError):
                errors.append("NoSurfaceDrop n_surface must be an integer.")
                continue
            if n_surface <= 0:
                continue
            for p, t in enumerate(T_list):
                if t < n_surface:
                    errors.append(
                        f"Panel {p} thickness {t} below NoSurfaceDrop requirement {n_surface}."
                    )

        for rule in rules:
            if not isinstance(rule, NoNearMidplaneDropRule):
                continue
            if not rule.config.enabled:
                continue
            if rule.config.mode.upper() != "HARD":
                continue
            raw_n = rule.config.params.get("n_core", rule.config.params.get("N", 1))
            try:
                n_core = int(raw_n)
            except (TypeError, ValueError):
                errors.append("NoNearMidplaneDrop n_core must be an integer.")
                continue
            if n_core <= 0 or R_full <= 0:
                continue
            protected_count = len(protected_full_rows(R_full=R_full, n_core=n_core))
            for p, t in enumerate(T_list):
                if t < protected_count:
                    errors.append(
                        "NoNearMidplaneDrop requires panel thickness >= protected core rows; "
                        f"panel {p} has T={t}, required={protected_count} for n_core={n_core} (R_full={R_full})."
                    )

        drop_pairing_rules = [
            rule
            for rule in rules
            if isinstance(rule, DropOffPairingRule)
            and rule.config.enabled
            and rule.config.mode.upper() == "HARD"
        ]
        if drop_pairing_rules and counts_semantics == CountsSemantics.EXACT:
            pair_rule = drop_pairing_rules[0]
            pair_0_90 = bool(pair_rule.config.params.get("pair_0_90", True))
            pair_pm45 = bool(pair_rule.config.params.get("pair_pm45", True))
            idx0 = ANGLE_INDEX["0"]
            idx90 = ANGLE_INDEX["90"]
            idx_plus = ANGLE_INDEX["+45"]
            idx_minus = ANGLE_INDEX["-45"]
            if P > 1:
                for p in range(P - 1):
                    drop0 = norm_targets[p][idx0] - norm_targets[p + 1][idx0]
                    drop90 = norm_targets[p][idx90] - norm_targets[p + 1][idx90]
                    drop_plus = (
                        norm_targets[p][idx_plus] - norm_targets[p + 1][idx_plus]
                    )
                    drop_minus = (
                        norm_targets[p][idx_minus] - norm_targets[p + 1][idx_minus]
                    )
                    if pair_pm45 and drop_plus != drop_minus:
                        errors.append(
                            "Drop-off balance requires equal +45/-45 drop counts "
                            f"between panels {p} and {p + 1}: +45={drop_plus}, -45={drop_minus}."
                        )
                    if pair_0_90 and R_full % 2 == 0:
                        if drop0 % 2 != 0:
                            errors.append(
                                "Drop-off symmetry requires even 0-degree drop counts when R is even: "
                                f"boundary {p} has {drop0}."
                            )
                        if drop90 % 2 != 0:
                            errors.append(
                                "Drop-off symmetry requires even 90-degree drop counts when R is even: "
                                f"boundary {p} has {drop90}."
                            )
                    if symmetry_hard and pair_pm45 and (drop_plus > 0 or drop_minus > 0):
                        errors.append(
                            "Hard symmetry conflicts with hard drop-off balance for +/-45 drops; "
                            "Boeing notes symmetry/balance can conflict for multiple +/-45 drop couples."
                        )
                        break
        for rule in rules:
            if not isinstance(rule, OrientationPercentageRule):
                continue
            if not rule.config.enabled or rule.config.mode.upper() != "HARD":
                continue
            min_pct = _pct_to_fraction(rule.config.params.get("min_pct"))
            max_pct = _pct_to_fraction(rule.config.params.get("max_pct"))
            special_max_raw = rule.config.params.get("special_max_pct", {})
            special_max: Dict[str, float] = {}
            for key, value in special_max_raw.items():
                try:
                    group = _normalize_orientation_group_key(key)
                except ValueError as exc:
                    errors.append(str(exc))
                    continue
                pct = _pct_to_fraction(value)
                if pct is None:
                    continue
                prev = special_max.get(group)
                if prev is None or pct < prev:
                    special_max[group] = pct
            for p in range(P):
                t = T_list[p]
                idx0 = ANGLE_INDEX["0"]
                idx90 = ANGLE_INDEX["90"]
                idx_plus = ANGLE_INDEX["+45"]
                idx_minus = ANGLE_INDEX["-45"]
                group_targets = {
                    "0": norm_targets[p][idx0],
                    "90": norm_targets[p][idx90],
                    "+/-45": norm_targets[p][idx_plus] + norm_targets[p][idx_minus],
                }
                min_count = int(math.ceil(min_pct * t)) if min_pct is not None else 0
                for group in _ORIENTATION_GROUPS:
                    target = group_targets[group]
                    if min_pct is not None:
                        if counts_semantics == CountsSemantics.EXACT:
                            if target < min_count:
                                errors.append(
                                    "Panel "
                                    f"{p} target {group} below min_pct requirement."
                                )
                        elif target > 0 and target < min_count:
                            errors.append(
                                "Panel "
                                f"{p} target {group} below min_pct requirement."
                            )
                    max_pct_g = _pct_to_fraction(special_max.get(group, max_pct))
                    if max_pct_g is None:
                        continue
                    max_count = int(math.floor(max_pct_g * t))
                    if counts_semantics == CountsSemantics.EXACT:
                        if target > max_count:
                            errors.append(
                                "Panel "
                                f"{p} target {group} above max_pct requirement."
                            )
                    elif target > 0 and target > max_count:
                        errors.append(
                            "Panel "
                            f"{p} target {group} above max_pct requirement."
                        )
                    if max_count < min_count:
                        errors.append(
                            "Panel "
                            f"{p} group {group} has min_pct {min_count} > "
                            f"max_pct {max_count}."
                        )

                if (
                    counts_semantics == CountsSemantics.EXACT
                    and min_pct is not None
                    and (3 * min_count) > t
                ):
                    errors.append(f"Panel {p} min_pct requirements exceed T={t}.")

        return errors


__all__ = ["InputValidator"]
