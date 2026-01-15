from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence, Tuple

from sst.model.types import ANGLE_INDEX
from sst.rules.balance import BalanceRule
from sst.rules.base import _normalize_angle_value, _pct_to_fraction
from sst.rules.orientation_percentage import OrientationPercentageRule
from sst.rules.symmetry import SymmetryRule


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
    ) -> List[str]:
        errors: List[str] = []
        locks = locks or {}
        rules = rules or []
        T_list = [int(v) for v in T]
        P = len(T_list)
        if P == 0 and locks:
            errors.append("Locks provided but no panels defined.")
        for p, t in enumerate(T_list):
            if t < 0:
                errors.append(f"Panel {p} has negative ply count {t}.")
        R_full = max(T_list) if T_list else 0
        try:
            norm_targets = InputValidator._normalize_targets(targets, P)
        except ValueError as exc:
            errors.append(str(exc))
            norm_targets = [[0, 0, 0, 0] for _ in range(P)]

        locked_active = [0] * P
        locked_drop = [0] * P
        locked_counts = [[0, 0, 0, 0] for _ in range(P)]
        normalized_locks: Dict[Tuple[int, int], Optional[int]] = {}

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
            normalized_locks[(r, p)] = idx
            if idx is None:
                locked_drop[p] += 1
            else:
                locked_active[p] += 1
                locked_counts[p][idx] += 1

        for p in range(P):
            if locked_active[p] > T_list[p]:
                errors.append(
                    f"Panel {p} has {locked_active[p]} locked plies but T={T_list[p]}."
                )
            remaining_active_capacity = R_full - locked_drop[p]
            if remaining_active_capacity < T_list[p]:
                errors.append(
                    f"Panel {p} has only {remaining_active_capacity} available slots but T={T_list[p]}."
                )
            target_sum = sum(norm_targets[p])
            if target_sum > T_list[p]:
                errors.append(
                    f"Panel {p} targets sum {target_sum} exceeds T={T_list[p]}."
                )
            for a, target in enumerate(norm_targets[p]):
                if target < 0:
                    errors.append(f"Panel {p} target {a} is negative ({target}).")
                    continue
                if target > 0 and target < locked_counts[p][a]:
                    errors.append(
                        f"Panel {p} target {a}={target} below locked count {locked_counts[p][a]}."
                    )

        symmetry_hard = any(
            isinstance(rule, SymmetryRule)
            and rule.config.enabled
            and rule.config.mode.upper() == "HARD"
            for rule in rules
        )
        if symmetry_hard and R_full:
            for (r, p), idx in normalized_locks.items():
                mirror = R_full - 1 - r
                if mirror == r:
                    continue
                other = normalized_locks.get((mirror, p))
                if other is None:
                    continue
                if idx != other:
                    errors.append(
                        f"Symmetry conflict at panel {p} rows {r}/{mirror}."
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

        for rule in rules:
            if not isinstance(rule, OrientationPercentageRule):
                continue
            if not rule.config.enabled or rule.config.mode.upper() != "HARD":
                continue
            min_pct = _pct_to_fraction(rule.config.params.get("min_pct"))
            max_pct = _pct_to_fraction(rule.config.params.get("max_pct"))
            special_max_raw = rule.config.params.get("special_max_pct", {})
            special_max = {}
            for key, value in special_max_raw.items():
                try:
                    idx = _normalize_angle_value(key)
                except ValueError as exc:
                    errors.append(str(exc))
                    continue
                special_max[idx] = value
            for p in range(P):
                t = T_list[p]
                min_counts = []
                for a in range(4):
                    min_count = 0
                    if min_pct is not None:
                        min_count = int(math.ceil(min_pct * t))
                        target = norm_targets[p][a]
                        if target > 0 and target < min_count:
                            errors.append(
                                f"Panel {p} target {a} below min_pct requirement."
                            )
                    max_pct_a = _pct_to_fraction(special_max.get(a, max_pct))
                    if max_pct_a is not None:
                        max_count = int(math.floor(max_pct_a * t))
                        target = norm_targets[p][a]
                        if target > 0 and target > max_count:
                            errors.append(
                                f"Panel {p} target {a} above max_pct requirement."
                            )
                        if max_count < min_count:
                            errors.append(
                                f"Panel {p} angle {a} has min_pct {min_count} > max_pct {max_count}."
                            )
                    min_counts.append(min_count)
                if min_pct is not None and sum(min_counts) > t:
                    errors.append(
                        f"Panel {p} min_pct requirements exceed T={t}."
                    )

        return errors


__all__ = ["InputValidator"]
