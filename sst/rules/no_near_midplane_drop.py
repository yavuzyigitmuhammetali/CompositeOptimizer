from __future__ import annotations

from typing import List

from sst.rules.base import Rule, _bool_eq, _enforce_if


def protected_full_rows(*, R_full: int, n_core: int) -> List[int]:
    """Return full-grid row indices protected from DROP near the mid-plane.

    A full row r_full is protected iff:
        dist2 = abs(2*r_full - (R_full - 1))
        dist2 < 2*n_core
    """
    R_full_i = int(R_full)
    n_i = int(n_core)
    if R_full_i <= 0 or n_i <= 0:
        return []
    protected: List[int] = []
    for r_full in range(R_full_i):
        dist2 = abs(2 * r_full - (R_full_i - 1))
        if dist2 < 2 * n_i:
            protected.append(r_full)
    return protected


class NoNearMidplaneDropRule(Rule):
    name = "NoNearMidplaneDrop"

    def _n_core(self) -> int:
        # Canonical key: n_core. Accept legacy alias: N.
        raw = self.config.params.get("n_core", self.config.params.get("N", 1))
        try:
            return int(raw)
        except Exception:
            return 0

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        active = vars["active"]
        P = int(data["P"])
        R_full = int(data.get("R_full", data["R"]))
        row_map = data.get("row_map_full_to_model", list(range(R_full)))
        n_core = self._n_core()
        if n_core <= 0 or R_full <= 0:
            return None
        for r_full in protected_full_rows(R_full=R_full, n_core=n_core):
            r_model = row_map[r_full]
            for p in range(P):
                _enforce_if(model.Add(active[r_model][p] == 1), assumption)

    def add_soft(self, model, vars, data):
        active = vars["active"]
        P = int(data["P"])
        R_full = int(data.get("R_full", data["R"]))
        row_map = data.get("row_map_full_to_model", list(range(R_full)))
        n_core = self._n_core()
        if n_core <= 0 or R_full <= 0:
            return []
        profile = str(self.config.params.get("profile", "linear")).lower()
        use_linear = profile != "flat"
        penalties = []
        for r_full in protected_full_rows(R_full=R_full, n_core=n_core):
            dist2 = abs(2 * r_full - (R_full - 1))
            closeness = (2 * n_core - dist2) if use_linear else 1
            weight = int(self.config.weight) * int(closeness)
            r_model = row_map[r_full]
            for p in range(P):
                literal = active[r_model][p]
                if hasattr(literal, "Not"):
                    violation = literal.Not()
                else:
                    violation = _bool_eq(model, literal, 0, f"core_drop_{p}_{r_full}")
                penalties.append((violation, weight))
        return penalties


__all__ = ["NoNearMidplaneDropRule", "protected_full_rows"]

