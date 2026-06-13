from __future__ import annotations

from sst.model.types import ANGLE_INDEX
from sst.rules.base import Rule, _bool_and, _bool_or, _enforce_if


class CouplingRule(Rule):
    name = "Coupling"

    def _impl(self) -> str:
        params = self.config.params or {}
        impl = params.get("impl", "scan")
        text = str(impl).strip().lower()
        if text in ("scan", "legacy_adjacency"):
            return text
        raise ValueError(f"Unknown Coupling impl: {impl}")

    def _build_violations(self, model, vars, data):
        impl = self._impl()
        if impl == "scan":
            return self._build_violations_scan(model, vars, data)
        return self._build_violations_legacy_adjacency(model, vars, data)

    def _build_violations_scan(self, model, vars, data):
        angle_is = vars["angle_is"]
        active = vars["active"]
        R = data["R"]
        R_full = data.get("R_full", R)
        row_map = data.get("row_map_full_to_model")
        band_k = data.get("adjacency_band_k")
        P = data["P"]
        plus_idx = ANGLE_INDEX["+45"]
        minus_idx = ANGLE_INDEX["-45"]

        def map_row(r_full: int) -> int:
            return row_map[r_full] if row_map else r_full

        def in_band(idx: int) -> bool:
            if band_k is None:
                return True
            k = int(band_k)
            if k <= 0:
                return False
            return idx < k or idx >= R_full - k

        violations = []
        for p in range(P):
            prev_has = [
                model.NewBoolVar(f"couple_prev_has_{p}_{i}") for i in range(R_full + 1)
            ]
            prev_plus = [
                model.NewBoolVar(f"couple_prev_plus_{p}_{i}") for i in range(R_full + 1)
            ]
            prev_minus = [
                model.NewBoolVar(f"couple_prev_minus_{p}_{i}")
                for i in range(R_full + 1)
            ]
            model.Add(prev_has[0] == 0)
            model.Add(prev_plus[0] == 0)
            model.Add(prev_minus[0] == 0)

            prev_inband = None
            if band_k is not None:
                prev_inband = [
                    model.NewBoolVar(f"couple_prev_inband_{p}_{i}")
                    for i in range(R_full + 1)
                ]
                model.Add(prev_inband[0] == 0)

            next_has = [
                model.NewBoolVar(f"couple_next_has_{p}_{i}") for i in range(R_full + 1)
            ]
            next_plus = [
                model.NewBoolVar(f"couple_next_plus_{p}_{i}") for i in range(R_full + 1)
            ]
            next_minus = [
                model.NewBoolVar(f"couple_next_minus_{p}_{i}")
                for i in range(R_full + 1)
            ]
            model.Add(next_has[R_full] == 0)
            model.Add(next_plus[R_full] == 0)
            model.Add(next_minus[R_full] == 0)

            next_inband = None
            if band_k is not None:
                next_inband = [
                    model.NewBoolVar(f"couple_next_inband_{p}_{i}")
                    for i in range(R_full + 1)
                ]
                model.Add(next_inband[R_full] == 0)

            for r_full in range(R_full):
                r_idx = map_row(r_full)
                kept = active[r_idx][p]
                is_plus = angle_is[r_idx][plus_idx]
                is_minus = angle_is[r_idx][minus_idx]

                model.Add(prev_has[r_full + 1] == 1).OnlyEnforceIf(kept)
                model.Add(prev_has[r_full + 1] == prev_has[r_full]).OnlyEnforceIf(
                    kept.Not()
                )
                model.Add(prev_plus[r_full + 1] == is_plus).OnlyEnforceIf(kept)
                model.Add(prev_plus[r_full + 1] == prev_plus[r_full]).OnlyEnforceIf(
                    kept.Not()
                )
                model.Add(prev_minus[r_full + 1] == is_minus).OnlyEnforceIf(kept)
                model.Add(prev_minus[r_full + 1] == prev_minus[r_full]).OnlyEnforceIf(
                    kept.Not()
                )
                if prev_inband is not None:
                    if in_band(r_full):
                        model.Add(prev_inband[r_full + 1] == 1).OnlyEnforceIf(kept)
                    else:
                        model.Add(prev_inband[r_full + 1] == 0).OnlyEnforceIf(kept)
                    model.Add(
                        prev_inband[r_full + 1] == prev_inband[r_full]
                    ).OnlyEnforceIf(kept.Not())

            for r_full in reversed(range(R_full)):
                r_idx = map_row(r_full)
                kept = active[r_idx][p]
                is_plus = angle_is[r_idx][plus_idx]
                is_minus = angle_is[r_idx][minus_idx]

                model.Add(next_has[r_full] == 1).OnlyEnforceIf(kept)
                model.Add(next_has[r_full] == next_has[r_full + 1]).OnlyEnforceIf(
                    kept.Not()
                )
                model.Add(next_plus[r_full] == is_plus).OnlyEnforceIf(kept)
                model.Add(next_plus[r_full] == next_plus[r_full + 1]).OnlyEnforceIf(
                    kept.Not()
                )
                model.Add(next_minus[r_full] == is_minus).OnlyEnforceIf(kept)
                model.Add(next_minus[r_full] == next_minus[r_full + 1]).OnlyEnforceIf(
                    kept.Not()
                )
                if next_inband is not None:
                    if in_band(r_full):
                        model.Add(next_inband[r_full] == 1).OnlyEnforceIf(kept)
                    else:
                        model.Add(next_inband[r_full] == 0).OnlyEnforceIf(kept)
                    model.Add(
                        next_inband[r_full] == next_inband[r_full + 1]
                    ).OnlyEnforceIf(kept.Not())

            for r_full in range(R_full):
                r_idx = map_row(r_full)
                kept = active[r_idx][p]
                is_plus = angle_is[r_idx][plus_idx]
                is_minus = angle_is[r_idx][minus_idx]
                prev_exists = prev_has[r_full]
                next_exists = next_has[r_full + 1]
                prev_p = prev_plus[r_full]
                prev_m = prev_minus[r_full]
                next_p = next_plus[r_full + 1]
                next_m = next_minus[r_full + 1]

                if band_k is None:
                    gate = kept
                    prev_minus_ok = prev_m
                    next_minus_ok = next_m
                    prev_plus_ok = prev_p
                    next_plus_ok = next_p
                else:
                    if not in_band(r_full):
                        continue
                    assert prev_inband is not None
                    assert next_inband is not None
                    prev_adj = _bool_and(
                        model,
                        [prev_exists, prev_inband[r_full]],
                        f"couple_prev_adj_{p}_{r_full}",
                    )
                    next_adj = _bool_and(
                        model,
                        [next_exists, next_inband[r_full + 1]],
                        f"couple_next_adj_{p}_{r_full}",
                    )
                    has_adjacent = _bool_or(
                        model,
                        [prev_adj, next_adj],
                        f"couple_adjacent_{p}_{r_full}",
                    )
                    gate = _bool_and(
                        model, [kept, has_adjacent], f"couple_gate_{p}_{r_full}"
                    )
                    prev_minus_ok = _bool_and(
                        model,
                        [prev_adj, prev_m],
                        f"couple_prev_minus_ok_{p}_{r_full}",
                    )
                    next_minus_ok = _bool_and(
                        model,
                        [next_adj, next_m],
                        f"couple_next_minus_ok_{p}_{r_full}",
                    )
                    prev_plus_ok = _bool_and(
                        model,
                        [prev_adj, prev_p],
                        f"couple_prev_plus_ok_{p}_{r_full}",
                    )
                    next_plus_ok = _bool_and(
                        model,
                        [next_adj, next_p],
                        f"couple_next_plus_ok_{p}_{r_full}",
                    )

                violation_plus = _bool_and(
                    model,
                    [gate, is_plus, prev_minus_ok.Not(), next_minus_ok.Not()],
                    f"couple_violation_plus_{p}_{r_full}",
                )
                violation_minus = _bool_and(
                    model,
                    [gate, is_minus, prev_plus_ok.Not(), next_plus_ok.Not()],
                    f"couple_violation_minus_{p}_{r_full}",
                )
                violations.extend([violation_plus, violation_minus])

        return violations

    def _build_violations_legacy_adjacency(self, model, vars, data):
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

        if next_is_k is None:
            raise ValueError("Coupling legacy_adjacency requires adjacency variables.")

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
                    gate = kept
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
                    gate = _bool_and(
                        model,
                        [kept, has_adjacent],
                        f"couple_gate_{p}_{r}",
                    )

                violation_plus = _bool_and(
                    model,
                    [
                        gate,
                        angle_is[r_idx][plus_idx],
                        prev_minus.Not(),
                        next_minus.Not(),
                    ],
                    f"couple_violation_plus_{p}_{r}",
                )
                violation_minus = _bool_and(
                    model,
                    [
                        gate,
                        angle_is[r_idx][minus_idx],
                        prev_plus.Not(),
                        next_plus.Not(),
                    ],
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
