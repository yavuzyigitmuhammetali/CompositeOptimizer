from __future__ import annotations

from typing import List, Tuple

from sst.model.types import ANGLE_INDEX
from sst.rules.base import Rule, _bool_and, _bool_or, _enforce_if, _normalize_angle_value


_ORDER_PLUS_MINUS = "+45/-45"
_ORDER_MINUS_PLUS = "-45/+45"


class ExternalPliesRule(Rule):
    name = "ExternalPlies"

    def _validate_legacy_surface_angles(self) -> None:
        params = self.config.params or {}
        allowed = params.get("allowed_surface_angles")
        if allowed is None:
            forbid_0_90 = params.get("forbid_surface_0_90")
            if forbid_0_90 is False:
                raise ValueError(
                    "ExternalPlies no longer allows 0/90 surfaces; use allowed_orders."
                )
            return
        if not isinstance(allowed, (list, tuple)) or not allowed:
            raise ValueError("allowed_surface_angles must be a non-empty list")
        for value in allowed:
            idx = _normalize_angle_value(value)
            if idx is None:
                raise ValueError("DROP is not allowed in allowed_surface_angles")
            if idx in (ANGLE_INDEX["0"], ANGLE_INDEX["90"]):
                raise ValueError(
                    "ExternalPlies requires +/-45 for external plies; 0/90 not allowed."
                )

    def _parse_allowed_orders(self) -> Tuple[bool, bool]:
        params = self.config.params or {}
        allowed_orders = params.get("allowed_orders")
        allow_pm = False
        allow_mp = False
        if allowed_orders is not None:
            if isinstance(allowed_orders, str):
                allowed_orders = [allowed_orders]
            if not isinstance(allowed_orders, (list, tuple)) or not allowed_orders:
                raise ValueError("allowed_orders must be a non-empty list")
            for value in allowed_orders:
                if not isinstance(value, str):
                    raise ValueError("allowed_orders must contain strings")
                key = value.strip()
                if key == _ORDER_PLUS_MINUS:
                    allow_pm = True
                elif key == _ORDER_MINUS_PLUS:
                    allow_mp = True
                else:
                    raise ValueError(f"Unknown allowed_orders value: {value}")
        else:
            allow_pm = bool(params.get("order_plus_minus", False))
            allow_mp = bool(params.get("order_minus_plus", False))
            if not (allow_pm or allow_mp):
                allow_pm = True
                allow_mp = True
        self._validate_legacy_surface_angles()
        if not (allow_pm or allow_mp):
            raise ValueError("allowed_orders must include at least one order")
        return allow_pm, allow_mp

    def _parse_n_surface(self) -> int:
        params = self.config.params or {}
        n_surface = int(params.get("n_surface_plies", 2))
        if n_surface != 2:
            raise ValueError("ExternalPlies requires n_surface_plies=2")
        return n_surface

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

    def _apply_order_constraints(
        self,
        model,
        layer1,
        layer2,
        row_map,
        angle_is,
        angle_first: int,
        angle_second: int,
        *,
        label: str,
        order_var=None,
        assumption=None,
    ) -> None:
        def _condition(constraint):
            if order_var is not None and assumption is not None:
                constraint.OnlyEnforceIf([order_var, assumption])
            elif order_var is not None:
                constraint.OnlyEnforceIf(order_var)
            elif assumption is not None:
                constraint.OnlyEnforceIf(assumption)
            return constraint

        for r in range(len(layer1)):
            r_idx = row_map[r]
            _condition(
                model.AddImplication(layer1[r], angle_is[r_idx][angle_first])
            )
            _condition(
                model.AddImplication(layer2[r], angle_is[r_idx][angle_second])
            )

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

        n_surface = self._parse_n_surface()
        apply_both = bool(self.config.params.get("both_surfaces", False))
        if half_laminate:
            apply_both = False
        allow_pm, allow_mp = self._parse_allowed_orders()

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
            surfaces = []
            if top_layers:
                surfaces.append(top_layers)
            if bottom_layers:
                surfaces.append(bottom_layers)
            for surface_idx, layers in enumerate(surfaces):
                if len(layers) < 2:
                    continue
                layer1 = layers[0]
                layer2 = layers[1]
                if allow_pm and allow_mp:
                    order_pm = model.NewBoolVar(
                        f"surface_order_pm_{p}_{surface_idx}"
                    )
                    order_mp = model.NewBoolVar(
                        f"surface_order_mp_{p}_{surface_idx}"
                    )
                    _enforce_if(model.Add(order_pm + order_mp == 1), assumption)
                    self._apply_order_constraints(
                        model,
                        layer1,
                        layer2,
                        row_map,
                        angle_is,
                        ANGLE_INDEX["+45"],
                        ANGLE_INDEX["-45"],
                        label=f"surface_pm_{p}_{surface_idx}",
                        order_var=order_pm,
                        assumption=assumption,
                    )
                    self._apply_order_constraints(
                        model,
                        layer1,
                        layer2,
                        row_map,
                        angle_is,
                        ANGLE_INDEX["-45"],
                        ANGLE_INDEX["+45"],
                        label=f"surface_mp_{p}_{surface_idx}",
                        order_var=order_mp,
                        assumption=assumption,
                    )
                elif allow_pm:
                    self._apply_order_constraints(
                        model,
                        layer1,
                        layer2,
                        row_map,
                        angle_is,
                        ANGLE_INDEX["+45"],
                        ANGLE_INDEX["-45"],
                        label=f"surface_pm_{p}_{surface_idx}",
                        assumption=assumption,
                    )
                else:
                    self._apply_order_constraints(
                        model,
                        layer1,
                        layer2,
                        row_map,
                        angle_is,
                        ANGLE_INDEX["-45"],
                        ANGLE_INDEX["+45"],
                        label=f"surface_mp_{p}_{surface_idx}",
                        assumption=assumption,
                    )

    def _surface_soft_penalties(
        self,
        model,
        *,
        p: int,
        surface_idx: int,
        layers,
        row_map,
        angle_is,
        is_bad_map,
        allow_pm: bool,
        allow_mp: bool,
        weight: int,
        penalties,
    ) -> None:
        if len(layers) < 2:
            return
        layer1 = layers[0]
        layer2 = layers[1]
        R_use = len(layer1)
        plus_idx = ANGLE_INDEX["+45"]
        minus_idx = ANGLE_INDEX["-45"]

        v1_terms = []
        v2_terms = []
        l1_plus_terms = []
        l1_minus_terms = []
        l2_plus_terms = []
        l2_minus_terms = []

        for r in range(R_use):
            r_idx = row_map[r]
            v1_terms.append(
                _bool_and(
                    model,
                    [layer1[r], is_bad_map[r]],
                    f"surface_v1_bad_{p}_{surface_idx}_{r}",
                )
            )
            v2_terms.append(
                _bool_and(
                    model,
                    [layer2[r], is_bad_map[r]],
                    f"surface_v2_bad_{p}_{surface_idx}_{r}",
                )
            )
            l1_plus_terms.append(
                _bool_and(
                    model,
                    [layer1[r], angle_is[r_idx][plus_idx]],
                    f"surface_l1_plus_{p}_{surface_idx}_{r}",
                )
            )
            l1_minus_terms.append(
                _bool_and(
                    model,
                    [layer1[r], angle_is[r_idx][minus_idx]],
                    f"surface_l1_minus_{p}_{surface_idx}_{r}",
                )
            )
            l2_plus_terms.append(
                _bool_and(
                    model,
                    [layer2[r], angle_is[r_idx][plus_idx]],
                    f"surface_l2_plus_{p}_{surface_idx}_{r}",
                )
            )
            l2_minus_terms.append(
                _bool_and(
                    model,
                    [layer2[r], angle_is[r_idx][minus_idx]],
                    f"surface_l2_minus_{p}_{surface_idx}_{r}",
                )
            )

        v1_bad = _bool_or(
            model, v1_terms, f"surface_v1_bad_any_{p}_{surface_idx}"
        )
        v2_bad = _bool_or(
            model, v2_terms, f"surface_v2_bad_any_{p}_{surface_idx}"
        )

        l1_plus = _bool_or(
            model, l1_plus_terms, f"surface_l1_plus_any_{p}_{surface_idx}"
        )
        l1_minus = _bool_or(
            model, l1_minus_terms, f"surface_l1_minus_any_{p}_{surface_idx}"
        )
        l2_plus = _bool_or(
            model, l2_plus_terms, f"surface_l2_plus_any_{p}_{surface_idx}"
        )
        l2_minus = _bool_or(
            model, l2_minus_terms, f"surface_l2_minus_any_{p}_{surface_idx}"
        )

        l1_pm = _bool_or(
            model, [l1_plus, l1_minus], f"surface_l1_pm_{p}_{surface_idx}"
        )
        l2_pm = _bool_or(
            model, [l2_plus, l2_minus], f"surface_l2_pm_{p}_{surface_idx}"
        )

        allowed_terms = []
        if allow_pm:
            allowed_terms.append(
                _bool_and(
                    model,
                    [l1_plus, l2_minus],
                    f"surface_allowed_pm_{p}_{surface_idx}",
                )
            )
        if allow_mp:
            allowed_terms.append(
                _bool_and(
                    model,
                    [l1_minus, l2_plus],
                    f"surface_allowed_mp_{p}_{surface_idx}",
                )
            )
        allowed_any = _bool_or(
            model, allowed_terms, f"surface_allowed_any_{p}_{surface_idx}"
        )
        pair_wrong = _bool_and(
            model,
            [l1_pm, l2_pm, allowed_any.Not()],
            f"surface_pair_wrong_{p}_{surface_idx}",
        )

        big1 = weight * 10
        big2 = weight * 8
        mid = weight
        penalties.append((v1_bad, big1))
        penalties.append((v2_bad, big2))
        penalties.append((pair_wrong, mid))

    def add_soft(self, model, vars, data):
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

        n_surface = self._parse_n_surface()
        apply_both = bool(self.config.params.get("both_surfaces", False))
        if half_laminate:
            apply_both = False
        allow_pm, allow_mp = self._parse_allowed_orders()

        penalties = []
        weight = int(self.config.weight)

        for p in range(P):
            is_bad_map = []
            for r in range(R_use):
                r_idx = row_map[r]
                is_bad_map.append(
                    _bool_or(
                        model,
                        [
                            angle_is[r_idx][ANGLE_INDEX["0"]],
                            angle_is[r_idx][ANGLE_INDEX["90"]],
                        ],
                        f"surface_is_bad_{p}_{r}",
                    )
                )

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
            surfaces = []
            if top_layers:
                surfaces.append(top_layers)
            if bottom_layers:
                surfaces.append(bottom_layers)
            for surface_idx, layers in enumerate(surfaces):
                self._surface_soft_penalties(
                    model,
                    p=p,
                    surface_idx=surface_idx,
                    layers=layers,
                    row_map=row_map,
                    angle_is=angle_is,
                    is_bad_map=is_bad_map,
                    allow_pm=allow_pm,
                    allow_mp=allow_mp,
                    weight=weight,
                    penalties=penalties,
                )
        return penalties


__all__ = ["ExternalPliesRule"]
