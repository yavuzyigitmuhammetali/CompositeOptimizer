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
        cluster_window = int(self.config.params.get("cluster_window", 3))
        cluster_k = int(self.config.params.get("cluster_k", 2))
        cluster_weight = int(self.config.params.get("cluster_weight", 1))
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
            if cluster_window > 1 and cluster_window <= R_full:
                for a in range(4):
                    for start in range(R_full - cluster_window + 1):
                        window_cells = []
                        for r_full in range(start, start + cluster_window):
                            r = row_map[r_full]
                            window_cells.append(cell_is[r][p][a])
                        count = model.NewIntVar(
                            0, cluster_window, f"reg_cluster_count_{p}_{a}_{start}"
                        )
                        model.Add(count == sum(window_cells))
                        excess = model.NewIntVar(
                            0, cluster_window, f"reg_cluster_excess_{p}_{a}_{start}"
                        )
                        model.Add(excess >= count - cluster_k)
                        penalties.append(
                            (excess, self.config.weight * cluster_weight)
                        )
        return penalties

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        return None


__all__ = ["RegularDistributionRule"]
