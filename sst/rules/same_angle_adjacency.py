from __future__ import annotations

from sst.rules.base import Rule, _bool_and, _bool_eq


class SameAngleAdjacencyRule(Rule):
    name = "SameAngleAdjacency"

    def _build_linear_violations(self, model, vars, data):
        angle = vars["angle"]
        active = vars["active"]
        R = data["R"]
        R_full = data.get("R_full", R)
        row_map = data.get("row_map_full_to_model")
        band_k = data.get("adjacency_band_k")
        P = data["P"]

        def in_band(idx: int) -> bool:
            if band_k is None:
                return True
            return idx < band_k or idx >= R_full - band_k

        none_symbol = 4
        violations = []
        for p in range(P):
            prev_angle = [
                model.NewIntVar(0, none_symbol, f"same_prev_angle_{p}_{i}")
                for i in range(R_full + 1)
            ]
            prev_inband = [
                model.NewBoolVar(f"same_prev_inband_{p}_{i}")
                for i in range(R_full + 1)
            ]
            model.Add(prev_angle[0] == none_symbol)
            model.Add(prev_inband[0] == 0)
            for i in range(R_full):
                r_idx = row_map[i] if row_map else i
                kept = active[r_idx][p]
                angle_i = angle[r_idx]

                prev_has = model.NewBoolVar(f"same_prev_has_{p}_{i}")
                model.Add(prev_angle[i] != none_symbol).OnlyEnforceIf(prev_has)
                model.Add(prev_angle[i] == none_symbol).OnlyEnforceIf(prev_has.Not())

                if in_band(i):
                    should_check = _bool_and(
                        model,
                        [prev_has, prev_inband[i], kept],
                        f"same_should_{p}_{i}",
                    )
                else:
                    should_check = model.NewBoolVar(f"same_should_{p}_{i}")
                    model.Add(should_check == 0)

                same = _bool_eq(model, prev_angle[i], angle_i, f"same_eq_{p}_{i}")
                violation = model.NewBoolVar(f"same_violation_{p}_{i}")
                model.Add(violation == 0).OnlyEnforceIf(should_check.Not())
                model.Add(violation == same).OnlyEnforceIf(should_check)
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

    def add_soft(self, model, vars, data):
        penalties = []
        violations = self._build_linear_violations(model, vars, data)
        for violation in violations:
            penalties.append((violation, self.config.weight))
        return penalties

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        return None


__all__ = ["SameAngleAdjacencyRule"]
