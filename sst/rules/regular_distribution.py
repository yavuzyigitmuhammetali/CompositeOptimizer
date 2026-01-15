from __future__ import annotations

from sst.rules.base import Rule


class RegularDistributionRule(Rule):
    name = "RegularDistribution"

    def add_soft(self, model, vars, data):
        cell_is = vars["cell_is"]
        count_theta = vars["count_theta"]
        R = data["R"]
        R_full = data.get("R_full", R)
        row_map = data.get("row_map_full_to_model", list(range(R)))
        P = data["P"]
        penalties = []
        for p in range(P):
            t = data["T"][p]
            for a in range(4):
                prev = None
                for r_full in range(R_full):
                    r = row_map[r_full]
                    cum = model.NewIntVar(0, t, f"cum_{p}_{a}_{r_full}")
                    if r_full == 0:
                        model.Add(cum == cell_is[r][p][a])
                    else:
                        model.Add(cum == prev + cell_is[r][p][a])
                    prev = cum
                    max_dev = max(t * t, (r_full + 1) * t)
                    diff = model.NewIntVar(0, max_dev, f"reg_diff_{p}_{a}_{r_full}")
                    model.AddAbsEquality(
                        diff, cum * t - (r_full + 1) * count_theta[p][a]
                    )
                    penalties.append((diff, self.config.weight))
        return penalties

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        return None


__all__ = ["RegularDistributionRule"]
