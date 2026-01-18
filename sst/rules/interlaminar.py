from __future__ import annotations

from sst.model.types import ANGLE_INDEX
from sst.rules.base import Rule, _bool_and, _enforce_if


class InterlaminarShearRule(Rule):
    name = "InterlaminarShear"

    def _bad_pairs(self):
        variant = str(self.config.params.get("variant", "0_90")).strip().upper()
        idx0 = ANGLE_INDEX["0"]
        idx90 = ANGLE_INDEX["90"]
        if variant in (
            "0_90",
            "BASELINE",
            "STANDARD",
            "DELTA_45",
            "MAX_DELTA_45",
            "STRICT",
        ):
            return [(idx0, idx90), (idx90, idx0)]
        raise ValueError(f"Unknown disorientation variant: {variant}")

    def _build_linear_violations(self, model, vars, data):
        angle = vars["angle"]
        active = vars["active"]
        R = data["R"]
        R_full = data.get("R_full", R)
        row_map = data.get("row_map_full_to_model")
        band_k = data.get("adjacency_band_k")
        P = data["P"]
        bad_pairs = self._bad_pairs()
        allowed_pairs = [
            (a, b)
            for a in range(4)
            for b in range(4)
            if (a, b) not in bad_pairs
        ]

        def in_band(idx: int) -> bool:
            if band_k is None:
                return True
            return idx < band_k or idx >= R_full - band_k
        none_symbol = 4
        violations = []
        for p in range(P):
            prev_angle = [
                model.NewIntVar(0, none_symbol, f"shear_prev_angle_{p}_{i}")
                for i in range(R_full + 1)
            ]
            prev_inband = [
                model.NewBoolVar(f"shear_prev_inband_{p}_{i}")
                for i in range(R_full + 1)
            ]
            model.Add(prev_angle[0] == none_symbol)
            model.Add(prev_inband[0] == 0)
            for i in range(R_full):
                r_idx = row_map[i] if row_map else i
                kept = active[r_idx][p]
                angle_i = angle[r_idx]

                prev_has = model.NewBoolVar(f"shear_prev_has_{p}_{i}")
                model.Add(prev_angle[i] != none_symbol).OnlyEnforceIf(prev_has)
                model.Add(prev_angle[i] == none_symbol).OnlyEnforceIf(prev_has.Not())

                if in_band(i):
                    should_check = _bool_and(
                        model,
                        [prev_has, prev_inband[i], kept],
                        f"shear_should_{p}_{i}",
                    )
                else:
                    should_check = model.NewBoolVar(f"shear_should_{p}_{i}")
                    model.Add(should_check == 0)

                violation = model.NewBoolVar(f"shear_violation_{p}_{i}")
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

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        violations = self._build_linear_violations(model, vars, data)
        for violation in violations:
            _enforce_if(model.Add(violation == 0), assumption)

    def add_soft(self, model, vars, data):
        penalties = []
        violations = self._build_linear_violations(model, vars, data)
        for violation in violations:
            penalties.append((violation, self.config.weight))
        return penalties


__all__ = ["InterlaminarShearRule"]
