from __future__ import annotations

from sst.rules.base import Rule, _bool_neq, _enforce_if


class SymmetryRule(Rule):
    name = "Symmetry"

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        angle = vars["angle"]
        active = vars["active"]
        R = data["R"]
        P = data["P"]
        for r in range(R):
            mirror = R - 1 - r
            if r >= mirror:
                continue
            _enforce_if(model.Add(angle[r] == angle[mirror]), assumption)
            for p in range(P):
                _enforce_if(
                    model.Add(active[r][p] == active[mirror][p]), assumption
                )

    def add_soft(self, model, vars, data):
        angle = vars["angle"]
        active = vars["active"]
        R = data["R"]
        P = data["P"]
        penalties = []
        for r in range(R):
            mirror = R - 1 - r
            if r >= mirror:
                continue
            dist_weight = abs(2 * r - (R - 1)) + 1
            angle_mismatch = _bool_neq(
                model, angle[r], angle[mirror], f"sym_angle_mismatch_{r}"
            )
            penalties.append((angle_mismatch, self.config.weight * dist_weight))
            for p in range(P):
                active_mismatch = _bool_neq(
                    model,
                    active[r][p],
                    active[mirror][p],
                    f"sym_active_mismatch_{r}_{p}",
                )
                penalties.append((active_mismatch, self.config.weight * dist_weight))
        return penalties


__all__ = ["SymmetryRule"]
