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
        gate_angle = bool(self.config.params.get("gate_angle_on_joint_activity", False))
        penalties = []
        for r in range(R):
            mirror = R - 1 - r
            if r >= mirror:
                continue
            dist_weight = abs(2 * r - (R - 1)) + 1
            angle_mismatch = _bool_neq(
                model, angle[r], angle[mirror], f"sym_angle_mismatch_{r}"
            )
            if gate_angle:
                both_active = []
                for p in range(P):
                    pair_active = model.NewBoolVar(f"sym_both_active_{r}_{p}")
                    model.Add(pair_active <= active[r][p])
                    model.Add(pair_active <= active[mirror][p])
                    model.Add(pair_active >= active[r][p] + active[mirror][p] - 1)
                    both_active.append(pair_active)

                pair_active_any = model.NewBoolVar(f"sym_pair_active_any_{r}")
                if both_active:
                    model.Add(pair_active_any <= sum(both_active))
                    for lit in both_active:
                        model.Add(pair_active_any >= lit)
                else:
                    model.Add(pair_active_any == 0)

                angle_mismatch_effective = model.NewBoolVar(
                    f"sym_angle_mismatch_eff_{r}"
                )
                model.Add(angle_mismatch_effective <= angle_mismatch)
                model.Add(angle_mismatch_effective <= pair_active_any)
                model.Add(angle_mismatch_effective >= angle_mismatch + pair_active_any - 1)
                penalties.append(
                    (angle_mismatch_effective, self.config.weight * dist_weight)
                )
            else:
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
