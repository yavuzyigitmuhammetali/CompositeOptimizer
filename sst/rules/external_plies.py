from __future__ import annotations

from sst.model.types import ANGLE_INDEX
from sst.rules.base import Rule, _bool_and, _bool_or, _enforce_if


class ExternalPliesRule(Rule):
    name = "ExternalPlies"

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
        if half_laminate:
            R_use = data["R"]
            row_map = list(range(R_use))
        else:
            R_use = R_full
            row_map = data.get("row_map_full_to_model", list(range(R_use)))
        n_surface = int(self.config.params.get("n_surface_plies", 1))
        if n_surface not in (1, 2):
            raise ValueError("n_surface_plies must be 1 or 2")
        apply_both = bool(self.config.params.get("both_surfaces", False))
        if half_laminate:
            apply_both = False
        plus_idx = ANGLE_INDEX["+45"]
        minus_idx = ANGLE_INDEX["-45"]

        is_pm_map = []
        for r in range(R_use):
            r_idx = row_map[r]
            is_pm_map.append(
                _bool_or(
                    model,
                    [angle_is[r_idx][plus_idx], angle_is[r_idx][minus_idx]],
                    f"pm45_surface_{r}",
                )
            )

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
                        model.AddImplication(layers[r], is_pm_map[r]), assumption
                    )

    def add_soft(self, model, vars, data):
        angle_is = vars["angle_is"]
        active = vars["active"]
        next_is_k = vars.get("next_is_k")
        has_below = vars.get("has_below")
        P = data["P"]
        half_laminate = data.get("half_laminate", False)
        R_full = data.get("R_full", data["R"])
        if half_laminate:
            R_use = data["R"]
            row_map = list(range(R_use))
        else:
            R_use = R_full
            row_map = data.get("row_map_full_to_model", list(range(R_use)))
        n_surface = int(self.config.params.get("n_surface_plies", 1))
        if n_surface not in (1, 2):
            raise ValueError("n_surface_plies must be 1 or 2")
        apply_both = bool(self.config.params.get("both_surfaces", False))
        if half_laminate:
            apply_both = False
        plus_idx = ANGLE_INDEX["+45"]
        minus_idx = ANGLE_INDEX["-45"]
        penalties = []

        is_pm_map = []
        for r in range(R_use):
            r_idx = row_map[r]
            is_pm_map.append(
                _bool_or(
                    model,
                    [angle_is[r_idx][plus_idx], angle_is[r_idx][minus_idx]],
                    f"pm45_surface_s_{r}",
                )
            )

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
                        [layers[r], is_pm_map[r].Not()],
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
                                angle_is[r_idx][plus_idx],
                                angle_is[r_idx][minus_idx],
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
