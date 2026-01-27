from __future__ import annotations

from sst.model.types import ANGLE_INDEX
from sst.rules.base import Rule, _bool_and, _bool_or, _enforce_if


class CouplingRule(Rule):
    name = "Coupling"

    def _build_violations(self, model, vars, data):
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

        def in_band(idx: int) -> bool:
            if band_k is None:
                return True
            return idx < band_k or idx >= R_full - band_k

        def neighbor_angle_bools(
            *,
            candidates,
            name_prefix: str,
        ):
            sum_candidates = sum(adj for _, adj in candidates)
            next_plus = model.NewBoolVar(f"{name_prefix}_plus")
            next_minus = model.NewBoolVar(f"{name_prefix}_minus")
            model.Add(next_plus <= sum_candidates)
            model.Add(next_minus <= sum_candidates)
            for k, adj in candidates:
                k_idx = row_map[k] if row_map else k
                angle_plus = angle_is[k_idx][plus_idx]
                angle_minus = angle_is[k_idx][minus_idx]
                model.Add(next_plus <= angle_plus + (1 - adj))
                model.Add(next_plus >= angle_plus + adj - 1)
                model.Add(next_minus <= angle_minus + (1 - adj))
                model.Add(next_minus >= angle_minus + adj - 1)
            return next_plus, next_minus, sum_candidates

        violations = []
        for p in range(P):
            if next_is_k is None:
                # Fallback: only immediate neighbors (no drop-aware adjacency).
                for r in range(R):
                    if band_k is not None and not in_band(r):
                        continue
                    r_idx = row_map[r] if row_map else r
                    kept = active[r_idx][p]
                    if r > 0 and (band_k is None or in_band(r - 1)):
                        prev_plus = _bool_and(
                            model,
                            [active[r_idx - 1][p], angle_is[r_idx - 1][plus_idx]],
                            f"couple_prev_plus_{p}_{r}",
                        )
                        prev_minus = _bool_and(
                            model,
                            [active[r_idx - 1][p], angle_is[r_idx - 1][minus_idx]],
                            f"couple_prev_minus_{p}_{r}",
                        )
                    else:
                        prev_plus = model.NewBoolVar(f"couple_prev_plus_{p}_{r}")
                        prev_minus = model.NewBoolVar(f"couple_prev_minus_{p}_{r}")
                        model.Add(prev_plus == 0)
                        model.Add(prev_minus == 0)
                    if r + 1 < R and (band_k is None or in_band(r + 1)):
                        next_plus = _bool_and(
                            model,
                            [active[r_idx + 1][p], angle_is[r_idx + 1][plus_idx]],
                            f"couple_next_plus_{p}_{r}",
                        )
                        next_minus = _bool_and(
                            model,
                            [active[r_idx + 1][p], angle_is[r_idx + 1][minus_idx]],
                            f"couple_next_minus_{p}_{r}",
                        )
                    else:
                        next_plus = model.NewBoolVar(f"couple_next_plus_{p}_{r}")
                        next_minus = model.NewBoolVar(f"couple_next_minus_{p}_{r}")
                        model.Add(next_plus == 0)
                        model.Add(next_minus == 0)
                    if band_k is None:
                        should_check = kept
                    else:
                        prev_exists = model.NewBoolVar(f"couple_prev_exists_{p}_{r}")
                        next_exists = model.NewBoolVar(f"couple_next_exists_{p}_{r}")
                        if r > 0 and in_band(r - 1):
                            model.Add(prev_exists == active[r_idx - 1][p])
                        else:
                            model.Add(prev_exists == 0)
                        if r + 1 < R and in_band(r + 1):
                            model.Add(next_exists == active[r_idx + 1][p])
                        else:
                            model.Add(next_exists == 0)
                        has_adjacent = _bool_or(
                            model,
                            [prev_exists, next_exists],
                            f"couple_adjacent_{p}_{r}",
                        )
                        should_check = _bool_and(
                            model,
                            [kept, has_adjacent],
                            f"couple_should_{p}_{r}",
                        )
                    paired_plus = _bool_or(
                        model,
                        [prev_minus, next_minus],
                        f"couple_pair_plus_{p}_{r}",
                    )
                    paired_minus = _bool_or(
                        model,
                        [prev_plus, next_plus],
                        f"couple_pair_minus_{p}_{r}",
                    )
                    violation_plus = _bool_and(
                        model,
                        [should_check, angle_is[r_idx][plus_idx], paired_plus.Not()],
                        f"couple_violation_plus_{p}_{r}",
                    )
                    violation_minus = _bool_and(
                        model,
                        [should_check, angle_is[r_idx][minus_idx], paired_minus.Not()],
                        f"couple_violation_minus_{p}_{r}",
                    )
                    violations.extend([violation_plus, violation_minus])
                continue

            for r in range(R_full):
                if band_k is not None and not in_band(r):
                    continue
                r_idx = row_map[r] if row_map else r
                kept = active[r_idx][p]
                prev_candidates = []
                for k in range(r):
                    if band_k is not None and not in_band(k):
                        continue
                    adj = next_is_k[k][r][p]
                    if adj is None:
                        continue
                    prev_candidates.append((k, adj))
                next_candidates = []
                for k in range(r + 1, R_full):
                    if band_k is not None and not in_band(k):
                        continue
                    adj = next_is_k[r][k][p]
                    if adj is None:
                        continue
                    next_candidates.append((k, adj))

                prev_plus, prev_minus, sum_prev = neighbor_angle_bools(
                    candidates=prev_candidates,
                    name_prefix=f"couple_prev_{p}_{r}",
                )
                next_plus, next_minus, sum_next = neighbor_angle_bools(
                    candidates=next_candidates,
                    name_prefix=f"couple_next_{p}_{r}",
                )

                if band_k is None:
                    should_check = kept
                else:
                    prev_exists = model.NewBoolVar(f"couple_prev_exists_{p}_{r}")
                    next_exists = model.NewBoolVar(f"couple_next_exists_{p}_{r}")
                    model.Add(prev_exists == sum_prev)
                    model.Add(next_exists == sum_next)
                    has_adjacent = _bool_or(
                        model,
                        [prev_exists, next_exists],
                        f"couple_adjacent_{p}_{r}",
                    )
                    should_check = _bool_and(
                        model,
                        [kept, has_adjacent],
                        f"couple_should_{p}_{r}",
                    )

                paired_plus = _bool_or(
                    model,
                    [prev_minus, next_minus],
                    f"couple_pair_plus_{p}_{r}",
                )
                paired_minus = _bool_or(
                    model,
                    [prev_plus, next_plus],
                    f"couple_pair_minus_{p}_{r}",
                )
                violation_plus = _bool_and(
                    model,
                    [should_check, angle_is[r_idx][plus_idx], paired_plus.Not()],
                    f"couple_violation_plus_{p}_{r}",
                )
                violation_minus = _bool_and(
                    model,
                    [should_check, angle_is[r_idx][minus_idx], paired_minus.Not()],
                    f"couple_violation_minus_{p}_{r}",
                )
                violations.extend([violation_plus, violation_minus])

        return violations

    def add_soft(self, model, vars, data):
        penalties = []
        violations = self._build_violations(model, vars, data)
        for violation in violations:
            penalties.append((violation, self.config.weight))
        return penalties

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        violations = self._build_violations(model, vars, data)
        for violation in violations:
            _enforce_if(model.Add(violation == 0), assumption)


__all__ = ["CouplingRule"]
