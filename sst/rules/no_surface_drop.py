from __future__ import annotations

from sst.rules.base import Rule, _bool_eq, _enforce_if


class NoSurfaceDropRule(Rule):
    name = "NoSurfaceDrop"

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        active = vars["active"]
        P = data["P"]
        R_full = data.get("R_full", data["R"])
        row_map = data.get("row_map_full_to_model", list(range(R_full)))
        n_surface = int(self.config.params.get("n_surface", 1))
        if n_surface <= 0 or R_full <= 0:
            return None
        for r_full in range(min(n_surface, R_full)):
            r_model = row_map[r_full]
            for p in range(P):
                _enforce_if(model.Add(active[r_model][p] == 1), assumption)

    def add_soft(self, model, vars, data):
        active = vars["active"]
        P = data["P"]
        R_full = data.get("R_full", data["R"])
        row_map = data.get("row_map_full_to_model", list(range(R_full)))
        n_surface = int(self.config.params.get("n_surface", 1))
        if n_surface <= 0 or R_full <= 0:
            return []
        profile = str(self.config.params.get("profile", "linear")).lower()
        use_linear = profile != "flat"
        penalties = []
        for r_full in range(min(n_surface, R_full)):
            r_model = row_map[r_full]
            weight = (
                self.config.weight * (n_surface - r_full)
                if use_linear
                else self.config.weight
            )
            for p in range(P):
                literal = active[r_model][p]
                if hasattr(literal, "Not"):
                    violation = literal.Not()
                else:
                    violation = _bool_eq(
                        model, literal, 0, f"surface_drop_{p}_{r_full}"
                    )
                penalties.append((violation, weight))
        return penalties


__all__ = ["NoSurfaceDropRule"]
