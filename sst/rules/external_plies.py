from __future__ import annotations

from typing import List

from sst.model.types import ANGLE_INDEX
from sst.rules.base import (
    Rule,
    _bool_and,
    _bool_or,
    _enforce_if,
    _normalize_angle_value,
)


class ExternalPliesRule(Rule):
    name = "ExternalPlies"

    def _surface_angle_indices(self) -> List[int]:
        params = self.config.params or {}
        allowed = params.get("allowed_surface_angles")
        if allowed is None:
            forbid_0_90 = bool(params.get("forbid_surface_0_90", True))
            if forbid_0_90:
                allowed = ["+45", "-45"]
            else:
                allowed = ["0", "90", "+45", "-45"]
        if not isinstance(allowed, (list, tuple)) or not allowed:
            raise ValueError("allowed_surface_angles must be a non-empty list")
        indices = []
        for value in allowed:
            idx = _normalize_angle_value(value)
            if idx is None:
                raise ValueError("DROP is not allowed in allowed_surface_angles")
            indices.append(idx)
        return indices

    def _build_surface_layers(
        self,
        model,
        active,
        row_map,
        p: int,
        R_use: int,
        max_layers: int,
        n_surface: int,
        *,
        from_bottom: bool,
        label: str,
        assumption=None,
    ):
        if max_layers <= 0:
            return []
        counts = [None] * R_use
        if from_bottom:
            for r in reversed(range(R_use)):
                count = model.NewIntVar(0, R_use, f"{label}_suffix_{p}_{r}")
                if r == R_use - 1:
                    model.Add(count == active[row_map[r]][p])
                else:
                    model.Add(count == counts[r + 1] + active[row_map[r]][p])
                counts[r] = count
        else:
            for r in range(R_use):
                count = model.NewIntVar(0, R_use, f"{label}_prefix_{p}_{r}")
                if r == 0:
                    model.Add(count == active[row_map[r]][p])
                else:
                    model.Add(count == counts[r - 1] + active[row_map[r]][p])
                counts[r] = count
        layers = []
        for n in range(1, n_surface + 1):
            if max_layers < n:
                continue
            layer = []
            for r in range(R_use):
                is_layer = model.NewBoolVar(f"{label}_{n}_{p}_{r}")
                model.Add(counts[r] == n).OnlyEnforceIf(is_layer)
                model.AddImplication(is_layer, active[row_map[r]][p])
                layer.append(is_layer)
            _enforce_if(model.Add(sum(layer) == 1), assumption)
            layers.append(layer)
        return layers

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        angle_is = vars["angle_is"]
        active = vars["active"]
        P = data["P"]
        half_laminate = data.get("half_laminate", False)
        R_full = data.get("R_full", data["R"])
        full_row_map = data.get("row_map_full_to_model", list(range(R_full)))
        if half_laminate:
            R_use = data["R"]
            row_map = list(range(R_use))
        else:
            R_use = R_full
            row_map = full_row_map
        n_surface = int(self.config.params.get("n_surface_plies", 1))
        if n_surface not in (1, 2):
            raise ValueError("n_surface_plies must be 1 or 2")
        apply_both = bool(self.config.params.get("both_surfaces", False))
        if half_laminate:
            apply_both = False
        require_no_drop = bool(self.config.params.get("require_no_drop", False))
        surface_angles = self._surface_angle_indices()

        is_allowed_map = []
        for r_idx in range(R_use):
            is_allowed_map.append(
                _bool_or(
                    model,
                    [angle_is[r_idx][idx] for idx in surface_angles],
                    f"surface_allowed_{r_idx}",
                )
            )

        if require_no_drop:
            surface_rows = list(range(min(n_surface, R_full)))
            if apply_both:
                surface_rows += list(range(max(0, R_full - n_surface), R_full))
            surface_rows = sorted(set(surface_rows))
            for r_full in surface_rows:
                r_idx = full_row_map[r_full]
                _enforce_if(model.Add(is_allowed_map[r_idx] == 1), assumption)
                for p in range(P):
                    _enforce_if(model.Add(active[r_idx][p] == 1), assumption)
            return None

        for p in range(P):
            max_layers = (
                (data["T"][p] + 1) // 2 if half_laminate else data["T"][p]
            )
            top_layers = self._build_surface_layers(
                model,
                active,
                row_map,
                p,
                R_use,
                max_layers,
                n_surface,
                from_bottom=False,
                label="surface_top_h",
                assumption=assumption,
            )
            bottom_layers = []
            if apply_both:
                bottom_layers = self._build_surface_layers(
                    model,
                    active,
                    row_map,
                    p,
                    R_use,
                    max_layers,
                    n_surface,
                    from_bottom=True,
                    label="surface_bottom_h",
                    assumption=assumption,
                )
            for layers in top_layers + bottom_layers:
                for r in range(R_use):
                    _enforce_if(
                        model.AddImplication(layers[r], is_allowed_map[r]), assumption
                    )

    def add_soft(self, model, vars, data):
        angle_is = vars["angle_is"]
        active = vars["active"]
        next_is_k = vars.get("next_is_k")
        has_below = vars.get("has_below")
        P = data["P"]
        half_laminate = data.get("half_laminate", False)
        R_full = data.get("R_full", data["R"])
        full_row_map = data.get("row_map_full_to_model", list(range(R_full)))
        if half_laminate:
            R_use = data["R"]
            row_map = list(range(R_use))
        else:
            R_use = R_full
            row_map = full_row_map
        n_surface = int(self.config.params.get("n_surface_plies", 1))
        if n_surface not in (1, 2):
            raise ValueError("n_surface_plies must be 1 or 2")
        apply_both = bool(self.config.params.get("both_surfaces", False))
        if half_laminate:
            apply_both = False
        require_no_drop = bool(self.config.params.get("require_no_drop", False))
        surface_angles = self._surface_angle_indices()
        plus_idx = ANGLE_INDEX["+45"]
        minus_idx = ANGLE_INDEX["-45"]
        penalties = []

        is_allowed_map = []
        for r_idx in range(R_use):
            is_allowed_map.append(
                _bool_or(
                    model,
                    [angle_is[r_idx][idx] for idx in surface_angles],
                    f"surface_allowed_s_{r_idx}",
                )
            )

        if require_no_drop:
            surface_rows = list(range(min(n_surface, R_full)))
            if apply_both:
                surface_rows += list(range(max(0, R_full - n_surface), R_full))
            surface_rows = sorted(set(surface_rows))
            for p in range(P):
                for r_full in surface_rows:
                    r_idx = full_row_map[r_full]
                    violation = _bool_or(
                        model,
                        [active[r_idx][p].Not(), is_allowed_map[r_idx].Not()],
                        f"surface_required_violation_{p}_{r_full}",
                    )
                    penalties.append((violation, self.config.weight))
            return penalties

        for p in range(P):
            max_layers = (
                (data["T"][p] + 1) // 2 if half_laminate else data["T"][p]
            )
            top_layers = self._build_surface_layers(
                model,
                active,
                row_map,
                p,
                R_use,
                max_layers,
                n_surface,
                from_bottom=False,
                label="surface_top_s",
            )
            bottom_layers = []
            if apply_both:
                bottom_layers = self._build_surface_layers(
                    model,
                    active,
                    row_map,
                    p,
                    R_use,
                    max_layers,
                    n_surface,
                    from_bottom=True,
                    label="surface_bottom_s",
                )
            for layer_idx, layers in enumerate(top_layers + bottom_layers):
                for r in range(R_use):
                    violation = _bool_and(
                        model,
                        [layers[r], is_allowed_map[r].Not()],
                        f"ext_ply_violation_{p}_{layer_idx}_{r}",
                    )
                    penalties.append((violation, self.config.weight))
            if not top_layers or next_is_k is None or has_below is None:
                continue
            surface = top_layers[0]
            for r in range(R_use):
                r_idx = row_map[r]
                if r >= len(has_below) or has_below[r][p] is None:
                    continue
                surface_pm = _bool_and(
                    model,
                    [
                        surface[r],
                        _bool_or(
                            model,
                            [
                                angle_is[r_idx][ANGLE_INDEX["+45"]],
                                angle_is[r_idx][ANGLE_INDEX["-45"]],
                            ],
                            f"surface_pm45_{p}_{r}",
                        ),
                    ],
                    f"surface_pm_{p}_{r}",
                )
                good_pairs = []
                for k in range(r + 1, R_use):
                    adj = next_is_k[r][k][p]
                    if adj is None:
                        continue
                    k_idx = row_map[k]
                    good = _bool_and(
                        model,
                        [
                            adj,
                            angle_is[r_idx][plus_idx],
                            angle_is[k_idx][minus_idx],
                        ],
                        f"surface_pair_good_{p}_{r}_{k}",
                    )
                    good_pairs.append(good)
                if not good_pairs:
                    continue
                good_any = _bool_or(
                    model, good_pairs, f"surface_pair_good_any_{p}_{r}"
                )
                needs_pair = _bool_and(
                    model,
                    [surface_pm, has_below[r][p]],
                    f"surface_pair_need_{p}_{r}",
                )
                pref_violation = _bool_and(
                    model,
                    [needs_pair, good_any.Not()],
                    f"surface_pair_violation_{p}_{r}",
                )
                penalties.append((pref_violation, self.config.weight))
        return penalties


__all__ = ["ExternalPliesRule"]
