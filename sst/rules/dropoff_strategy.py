from __future__ import annotations

from enum import Enum
from typing import Dict, List, Sequence, Tuple

from ortools.sat.python import cp_model

from sst.model.types import ANGLE_INDEX
from sst.model.helpers import _intvar_ub, scale_lexicographic_tiers
from sst.rules.base import Rule, _bool_and, _bool_neq
from sst.rules.dropoff_helpers import ensure_drop_events, ensure_drop_event_angles


class DropOffComponent(str, Enum):
    LOCAL_ANTI_PACKAGE = "local_anti_package"
    BINNED_UNIFORMITY = "binned_uniformity"
    CUMULATIVE_DEVIATION = "cumulative_deviation"
    SURFACE_GUARD = "surface_guard"
    CROSS_BOUNDARY_STAGGER = "cross_boundary_stagger"
    DROP_AREA_BALANCE = "drop_area_balance"
    MIDPLANE_SYMMETRIC = "midplane_symmetric"


class DropOffStrategyId(str, Enum):
    FAST = "FAST"
    BALANCED = "BALANCED"
    BEST = "BEST"
    MULTI_PANEL = "MULTI_PANEL"
    SURFACE_GUARD = "SURFACE_GUARD"
    DROP_AREA_BALANCE = "DROP_AREA_BALANCE"
    SYMMETRIC_UNIFORM = "SYMMETRIC_UNIFORM"


DEFAULT_STRATEGY_ID = DropOffStrategyId.FAST

PROFILE_COMPONENTS: Dict[DropOffStrategyId, List[DropOffComponent]] = {
    DropOffStrategyId.FAST: [
        DropOffComponent.LOCAL_ANTI_PACKAGE,
        DropOffComponent.SURFACE_GUARD,
    ],
    DropOffStrategyId.BALANCED: [
        DropOffComponent.LOCAL_ANTI_PACKAGE,
        DropOffComponent.BINNED_UNIFORMITY,
        DropOffComponent.SURFACE_GUARD,
    ],
    DropOffStrategyId.BEST: [
        DropOffComponent.LOCAL_ANTI_PACKAGE,
        DropOffComponent.CUMULATIVE_DEVIATION,
        DropOffComponent.MIDPLANE_SYMMETRIC,
        DropOffComponent.SURFACE_GUARD,
    ],
    DropOffStrategyId.MULTI_PANEL: [
        DropOffComponent.LOCAL_ANTI_PACKAGE,
        DropOffComponent.CUMULATIVE_DEVIATION,
        DropOffComponent.MIDPLANE_SYMMETRIC,
        DropOffComponent.CROSS_BOUNDARY_STAGGER,
        DropOffComponent.SURFACE_GUARD,
    ],
    DropOffStrategyId.SURFACE_GUARD: [
        DropOffComponent.SURFACE_GUARD,
    ],
    DropOffStrategyId.DROP_AREA_BALANCE: [
        DropOffComponent.LOCAL_ANTI_PACKAGE,
        DropOffComponent.CUMULATIVE_DEVIATION,
        DropOffComponent.SURFACE_GUARD,
        DropOffComponent.DROP_AREA_BALANCE,
    ],
    DropOffStrategyId.SYMMETRIC_UNIFORM: [
        DropOffComponent.LOCAL_ANTI_PACKAGE,
        DropOffComponent.CUMULATIVE_DEVIATION,
        DropOffComponent.MIDPLANE_SYMMETRIC,
        DropOffComponent.SURFACE_GUARD,
    ],
}


_COMPONENT_WEIGHT_KEYS = {
    DropOffComponent.LOCAL_ANTI_PACKAGE: "anti_package_weight",
    DropOffComponent.BINNED_UNIFORMITY: "binned_weight",
    DropOffComponent.CUMULATIVE_DEVIATION: "cumulative_weight",
    DropOffComponent.SURFACE_GUARD: "surface_weight",
    DropOffComponent.CROSS_BOUNDARY_STAGGER: "stagger_weight",
    DropOffComponent.DROP_AREA_BALANCE: "balance_weight",
    DropOffComponent.MIDPLANE_SYMMETRIC: "midplane_weight",
}

_STRATEGY_ALIASES = {
    "BEST_PROFILE": DropOffStrategyId.BEST,
    "BESTPROFILE": DropOffStrategyId.BEST,
    "BEST_UNIFORM": DropOffStrategyId.BEST,
    "MULTIPANEL": DropOffStrategyId.MULTI_PANEL,
    "MULTI_PANEL": DropOffStrategyId.MULTI_PANEL,
    "MULTI-PANEL": DropOffStrategyId.MULTI_PANEL,
    "SURFACEGUARD": DropOffStrategyId.SURFACE_GUARD,
    "SURFACE_GUARD": DropOffStrategyId.SURFACE_GUARD,
    "SURFACE-GUARD": DropOffStrategyId.SURFACE_GUARD,
    "DROPAREA": DropOffStrategyId.DROP_AREA_BALANCE,
    "DROP_AREA": DropOffStrategyId.DROP_AREA_BALANCE,
    "DROP_AREA_BALANCE": DropOffStrategyId.DROP_AREA_BALANCE,
    "SYMMETRIC": DropOffStrategyId.SYMMETRIC_UNIFORM,
    "SYMMETRIC_UNIFORM": DropOffStrategyId.SYMMETRIC_UNIFORM,
    "SYMMETRIC-UNIFORM": DropOffStrategyId.SYMMETRIC_UNIFORM,
}

_MAX_INT64 = (1 << 63) - 1
_MAX_SAFE_OBJ = _MAX_INT64 - 1_000_000
_MAX_COEFF = 10**17


def _coerce_int(value, default: int) -> int:
    if isinstance(value, bool):
        return default
    try:
        value = int(value)
    except (TypeError, ValueError):
        return default
    return value


def normalize_strategy_id(value) -> Tuple[DropOffStrategyId, bool, str]:
    if value is None:
        return DEFAULT_STRATEGY_ID, True, DEFAULT_STRATEGY_ID.value
    raw = str(value).strip()
    if not raw:
        return DEFAULT_STRATEGY_ID, True, DEFAULT_STRATEGY_ID.value
    text = raw.upper().replace("-", "_").replace(" ", "_")
    if text in _STRATEGY_ALIASES:
        item = _STRATEGY_ALIASES[text]
        return item, True, item.value
    for item in DropOffStrategyId:
        if item.value == text:
            return item, True, item.value
    return DEFAULT_STRATEGY_ID, False, text


def _bin_ranges(length: int, bins: int) -> List[Tuple[int, int]]:
    if bins <= 0 or length <= 0:
        return []
    base = length // bins
    extra = length % bins
    ranges: List[Tuple[int, int]] = []
    start = 0
    for idx in range(bins):
        size = base + (1 if idx < extra else 0)
        end = start + size
        if size <= 0:
            break
        ranges.append((start, end))
        start = end
    return ranges


def _rounded_div(numer: int, denom: int) -> int:
    if denom <= 0:
        return 0
    return (numer + denom // 2) // denom


def _component_weight(params: Dict, component: DropOffComponent) -> int:
    key = _COMPONENT_WEIGHT_KEYS.get(component)
    if not key:
        return 1
    return max(0, _coerce_int(params.get(key, 1), 1))


def _objective_upper_bound(
    penalties: Sequence[Tuple[cp_model.IntVar, int]]
) -> int:
    total = 0
    for var, weight in penalties:
        if weight <= 0:
            continue
        total += weight * _intvar_ub(var)
        if total > _MAX_SAFE_OBJ:
            return total
    return total


def _scale_penalties(
    penalties: Sequence[Tuple[cp_model.IntVar, int]], scale_num: int, scale_den: int
) -> List[Tuple[cp_model.IntVar, int]]:
    if scale_den <= 0 or scale_num <= 0:
        return [(var, 0) for var, _ in penalties]
    scaled = []
    for var, weight in penalties:
        if weight <= 0:
            scaled.append((var, 0))
            continue
        new_weight = (weight * scale_num) // scale_den
        scaled.append((var, new_weight))
    return scaled


def _component_effective_weights(
    component_penalties: Dict[str, List[Tuple[cp_model.IntVar, int]]]
) -> Dict[str, int]:
    weights: Dict[str, int] = {}
    for comp, items in component_penalties.items():
        max_weight = 0
        for _, weight in items:
            if weight > max_weight:
                max_weight = weight
        weights[comp] = max_weight
    return weights


def _estimate_component_bounds(
    length: int,
    total_drops: Sequence[int],
    cover_count: int,
    stagger_delta: int,
) -> Dict[DropOffComponent, int]:
    bounds: Dict[DropOffComponent, int] = {}
    boundaries = len(total_drops)
    if length <= 0 or boundaries <= 0:
        for comp in DropOffComponent:
            bounds[comp] = 0
        return bounds

    max_cover = length // 4 if length > 0 else 0
    cover = max(0, min(cover_count, max_cover))
    stagger = max(0, min(stagger_delta, 2))

    total_drop_sum = sum(total_drops)
    bounds[DropOffComponent.LOCAL_ANTI_PACKAGE] = boundaries * max(0, length - 1)
    bounds[DropOffComponent.BINNED_UNIFORMITY] = boundaries * length
    bounds[DropOffComponent.CUMULATIVE_DEVIATION] = sum(
        length * length * int(td) for td in total_drops
    )
    bounds[DropOffComponent.SURFACE_GUARD] = boundaries * (2 * cover)
    bounds[DropOffComponent.CROSS_BOUNDARY_STAGGER] = max(0, boundaries - 1) * length * (
        2 * stagger + 1
    )
    bounds[DropOffComponent.DROP_AREA_BALANCE] = length * total_drop_sum
    bounds[DropOffComponent.MIDPLANE_SYMMETRIC] = boundaries * (length // 2)
    return bounds


def _anti_package_penalties(
    model: cp_model.CpModel,
    drop_by_boundary: Sequence[Sequence[cp_model.IntVar]],
    total_drops: Sequence[int],
    weight: int,
    tag: str,
) -> List[Tuple[cp_model.IntVar, int]]:
    penalties: List[Tuple[cp_model.IntVar, int]] = []
    if weight <= 0:
        return penalties
    for b, drops in enumerate(drop_by_boundary):
        if b < len(total_drops) and total_drops[b] <= 1:
            continue
        for k in range(len(drops) - 1):
            adj = _bool_and(model, [drops[k], drops[k + 1]], f"{tag}_adj_{b}_{k}")
            penalties.append((adj, weight))
    return penalties


def _binned_uniformity_penalties(
    model: cp_model.CpModel,
    drop_by_boundary: Sequence[Sequence[cp_model.IntVar]],
    total_drops: Sequence[int],
    bin_count: int,
    weight: int,
    tag: str,
) -> List[Tuple[cp_model.IntVar, int]]:
    penalties: List[Tuple[cp_model.IntVar, int]] = []
    if weight <= 0 or not drop_by_boundary:
        return penalties
    length = len(drop_by_boundary[0])
    if length <= 0:
        return penalties
    max_bins = min(8, length)
    bins = max(2, min(bin_count, max_bins))
    if bins <= 1:
        return penalties
    ranges = _bin_ranges(length, bins)
    for b, drops in enumerate(drop_by_boundary):
        if b < len(total_drops) and total_drops[b] <= 1:
            continue
        total = total_drops[b]
        for idx, (start, end) in enumerate(ranges):
            bin_size = end - start
            if bin_size <= 0:
                continue
            drop_count = model.NewIntVar(0, bin_size, f"{tag}_bin_count_{b}_{idx}")
            model.Add(drop_count == sum(drops[start:end]))
            target = _rounded_div(total * bin_size, length)
            dev = model.NewIntVar(0, length, f"{tag}_bin_dev_{b}_{idx}")
            model.Add(dev >= drop_count - target)
            model.Add(dev >= target - drop_count)
            penalties.append((dev, weight))
    return penalties


def _cumulative_uniformity_penalties(
    model: cp_model.CpModel,
    drop_by_boundary: Sequence[Sequence[cp_model.IntVar]],
    total_drops: Sequence[int],
    weight: int,
    tag: str,
) -> List[Tuple[cp_model.IntVar, int]]:
    penalties: List[Tuple[cp_model.IntVar, int]] = []
    if weight <= 0 or not drop_by_boundary:
        return penalties
    length = len(drop_by_boundary[0])
    if length <= 0:
        return penalties
    max_scaled = length * max(total_drops) if total_drops else 0
    for b, drops in enumerate(drop_by_boundary):
        total = total_drops[b]
        if total <= 1:
            continue
        prev = None
        for k, dvar in enumerate(drops):
            cum = model.NewIntVar(0, total, f"{tag}_cum_{b}_{k}")
            if prev is None:
                model.Add(cum == dvar)
            else:
                model.Add(cum == prev + dvar)
            prev = cum
            ideal_scaled = (k + 1) * total
            diff = model.NewIntVar(0, max_scaled, f"{tag}_diff_{b}_{k}")
            model.Add(diff >= cum * length - ideal_scaled)
            model.Add(diff >= ideal_scaled - cum * length)
            penalties.append((diff, weight))
    return penalties


def _surface_guard_penalties(
    drop_by_boundary: Sequence[Sequence[cp_model.IntVar]],
    total_drops: Sequence[int],
    cover_count: int,
    weight: int,
) -> List[Tuple[cp_model.IntVar, int]]:
    penalties: List[Tuple[cp_model.IntVar, int]] = []
    if weight <= 0 or cover_count <= 0 or not drop_by_boundary:
        return penalties
    length = len(drop_by_boundary[0])
    if length <= 0:
        return penalties
    max_cover = length // 4 if length > 0 else 0
    cover = max(0, min(cover_count, max_cover))
    if cover <= 0:
        return penalties
    surface_indices = list(range(cover)) + list(range(length - cover, length))
    for b, drops in enumerate(drop_by_boundary):
        if b < len(total_drops) and total_drops[b] == 0:
            continue
        for k in surface_indices:
            penalties.append((drops[k], weight))
    return penalties


def _cross_boundary_stagger_penalties(
    model: cp_model.CpModel,
    drop_by_boundary: Sequence[Sequence[cp_model.IntVar]],
    total_drops: Sequence[int],
    delta: int,
    weight: int,
    tag: str,
) -> List[Tuple[cp_model.IntVar, int]]:
    penalties: List[Tuple[cp_model.IntVar, int]] = []
    if weight <= 0 or delta < 0 or len(drop_by_boundary) < 2:
        return penalties
    length = len(drop_by_boundary[0])
    delta = min(delta, 2)
    for b in range(len(drop_by_boundary) - 1):
        if b < len(total_drops) - 1:
            if total_drops[b] == 0 or total_drops[b + 1] == 0:
                continue
        left = drop_by_boundary[b]
        right = drop_by_boundary[b + 1]
        for k in range(length):
            for offset in range(-delta, delta + 1):
                k2 = k + offset
                if k2 < 0 or k2 >= length:
                    continue
                overlap = _bool_and(
                    model,
                    [left[k], right[k2]],
                    f"{tag}_overlap_{b}_{k}_{offset}",
                )
                penalties.append((overlap, weight))
    return penalties


def _drop_area_balance_penalties(
    model: cp_model.CpModel,
    vars,
    data,
    total_drops: Sequence[int],
    weight: int,
    tag: str,
) -> List[Tuple[cp_model.IntVar, int]]:
    penalties: List[Tuple[cp_model.IntVar, int]] = []
    if weight <= 0:
        return penalties
    R_full = data.get("R_full", data.get("R", 0))
    P = data.get("P", 0)
    if R_full <= 0 or P <= 1:
        return penalties
    drop_event_angle = ensure_drop_event_angles(model, vars, data)
    idx_plus = ANGLE_INDEX["+45"]
    idx_minus = ANGLE_INDEX["-45"]
    for b in range(P - 1):
        if b < len(total_drops) and total_drops[b] == 0:
            continue
        prev = None
        for r in range(R_full):
            plus = drop_event_angle[r][b][idx_plus]
            minus = drop_event_angle[r][b][idx_minus]
            imbalance = model.NewIntVar(-R_full, R_full, f"{tag}_imb_{b}_{r}")
            if prev is None:
                model.Add(imbalance == plus - minus)
            else:
                model.Add(imbalance == prev + plus - minus)
            prev = imbalance
            dev = model.NewIntVar(0, R_full, f"{tag}_imb_abs_{b}_{r}")
            model.Add(dev >= imbalance)
            model.Add(dev >= -imbalance)
            penalties.append((dev, weight))
    return penalties


def _midplane_symmetry_penalties(
    model: cp_model.CpModel,
    drop_by_boundary: Sequence[Sequence[cp_model.IntVar]],
    total_drops: Sequence[int],
    weight: int,
    tag: str,
) -> List[Tuple[cp_model.IntVar, int]]:
    penalties: List[Tuple[cp_model.IntVar, int]] = []
    if weight <= 0 or not drop_by_boundary:
        return penalties
    length = len(drop_by_boundary[0])
    if length <= 1:
        return penalties
    for b, drops in enumerate(drop_by_boundary):
        if total_drops[b] <= 0:
            continue
        for k in range(length // 2):
            mirror = length - 1 - k
            viol = _bool_neq(model, drops[k], drops[mirror], f"{tag}_{b}_{k}")
            penalties.append((viol, weight))
    return penalties


class DropOffStrategyRule(Rule):
    name = "DropOffStrategy"
    supports_hard = False

    def add_soft(self, model: cp_model.CpModel, vars, data):
        params = self.config.params or {}
        strategy_raw = getattr(self.config, "strategy_id_raw", None)
        if strategy_raw is None:
            strategy_raw = getattr(self.config, "strategy_id", None)
        if strategy_raw is None:
            strategy_raw = params.get("strategy_id")
        strategy_id, strategy_known, strategy_norm = normalize_strategy_id(strategy_raw)
        base_weight_raw = _coerce_int(self.config.weight, 1)
        base_weight = base_weight_raw
        self.notes = []
        self.strategy_id_raw = strategy_raw
        if strategy_raw is not None and not strategy_known:
            self.notes.append(
                f"Unknown drop-off strategy '{strategy_raw}'; using {strategy_id.value}."
            )
        if (
            strategy_raw is not None
            and strategy_known
            and str(strategy_raw).strip()
            and str(strategy_raw).strip() != strategy_id.value
        ):
            self.notes.append(
                f"Drop-off strategy normalized from '{strategy_raw}' to {strategy_id.value}."
            )
        if base_weight <= 0:
            self.component_penalties = {}
            self.strategy_id = strategy_id.value
            self.component_ids = []
            self.component_weights = {}
            self.base_weight_raw = base_weight_raw
            self.base_weight_effective = 0
            if not any("scaled to zero" in str(note).lower() for note in self.notes):
                self.notes.append(
                    "Drop-off scaling reduced component weights to zero; drop-off penalties disabled."
                )
            return []

        R_full = data.get("R_full", data.get("R", 0))
        P = data.get("P", 0)
        if R_full <= 0 or P <= 1:
            self.component_penalties = {}
            self.strategy_id = strategy_id.value
            self.component_ids = []
            self.component_weights = {}
            self.base_weight_raw = base_weight_raw
            self.base_weight_effective = 0
            return []

        drop_events = ensure_drop_events(model, vars, data)
        drop_by_boundary = [
            [drop_events[r][b] for r in range(R_full)] for b in range(P - 1)
        ]
        T = data.get("T", [0] * P)
        total_drops = [max(0, int(T[b]) - int(T[b + 1])) for b in range(P - 1)]

        components = PROFILE_COMPONENTS.get(strategy_id, [])
        penalties: List[Tuple[cp_model.IntVar, int]] = []
        component_penalties_raw: Dict[str, List[Tuple[cp_model.IntVar, int]]] = {}

        bin_count = _coerce_int(params.get("bin_count", 4), 4)
        cover_count = _coerce_int(params.get("cover_count", 2), 2)
        stagger_delta = _coerce_int(params.get("stagger_delta", 1), 1)
        lexicographic = bool(params.get("lexicographic", False))

        bounds = _estimate_component_bounds(
            R_full, total_drops, cover_count, stagger_delta
        )
        bound_sum = 0
        for component in components:
            comp_weight = _component_weight(params, component)
            if comp_weight <= 0:
                continue
            bound_sum += bounds.get(component, 0) * comp_weight
        if bound_sum > 0:
            max_base = _MAX_SAFE_OBJ // bound_sum
            if max_base < base_weight:
                self.notes.append(
                    f"Drop-off weight scaled from {base_weight} to {max_base} to avoid objective overflow."
                )
                base_weight = max_base
        max_comp_weight = 1
        if components:
            max_comp_weight = max(
                _component_weight(params, component) for component in components
            )
        if max_comp_weight > 0:
            max_base_coeff = _MAX_COEFF // max_comp_weight
            if max_base_coeff < base_weight:
                self.notes.append(
                    f"Drop-off weight scaled from {base_weight} to {max_base_coeff} to keep coefficients in range."
                )
                base_weight = max_base_coeff
        if base_weight <= 0:
            self.component_penalties = {}
            self.strategy_id = strategy_id.value
            self.component_ids = []
            self.component_weights = {}
            self.base_weight_raw = base_weight_raw
            self.base_weight_effective = 0
            if not any("scaled to zero" in str(note).lower() for note in self.notes):
                self.notes.append(
                    "Drop-off scaling reduced component weights to zero; drop-off penalties disabled."
                )
            return []

        for component in components:
            comp_weight = _component_weight(params, component)
            effective_weight = base_weight * comp_weight
            if effective_weight <= 0:
                continue
            if component == DropOffComponent.LOCAL_ANTI_PACKAGE:
                items = _anti_package_penalties(
                    model, drop_by_boundary, total_drops, effective_weight, "drop_pack"
                )
            elif component == DropOffComponent.BINNED_UNIFORMITY:
                items = _binned_uniformity_penalties(
                    model,
                    drop_by_boundary,
                    total_drops,
                    bin_count,
                    effective_weight,
                    "drop_bin",
                )
            elif component == DropOffComponent.CUMULATIVE_DEVIATION:
                items = _cumulative_uniformity_penalties(
                    model,
                    drop_by_boundary,
                    total_drops,
                    effective_weight,
                    "drop_cum",
                )
            elif component == DropOffComponent.SURFACE_GUARD:
                items = _surface_guard_penalties(
                    drop_by_boundary, total_drops, cover_count, effective_weight
                )
            elif component == DropOffComponent.CROSS_BOUNDARY_STAGGER:
                items = _cross_boundary_stagger_penalties(
                    model,
                    drop_by_boundary,
                    total_drops,
                    stagger_delta,
                    effective_weight,
                    "drop_stagger",
                )
            elif component == DropOffComponent.DROP_AREA_BALANCE:
                items = _drop_area_balance_penalties(
                    model, vars, data, total_drops, effective_weight, "drop_balance"
                )
            elif component == DropOffComponent.MIDPLANE_SYMMETRIC:
                items = _midplane_symmetry_penalties(
                    model,
                    drop_by_boundary,
                    total_drops,
                    effective_weight,
                    "drop_midplane",
                )
            else:
                items = []
            if items:
                penalties.extend(items)
                component_penalties_raw[component.value] = items

        component_penalties = component_penalties_raw
        if lexicographic and component_penalties_raw:
            tiers = [
                [
                    *component_penalties_raw.get(
                        DropOffComponent.SURFACE_GUARD.value, []
                    ),
                    *component_penalties_raw.get(
                        DropOffComponent.MIDPLANE_SYMMETRIC.value, []
                    ),
                ],
                component_penalties_raw.get(
                    DropOffComponent.LOCAL_ANTI_PACKAGE.value, []
                ),
                [
                    *component_penalties_raw.get(
                        DropOffComponent.BINNED_UNIFORMITY.value, []
                    ),
                    *component_penalties_raw.get(
                        DropOffComponent.CUMULATIVE_DEVIATION.value, []
                    ),
                ],
                component_penalties_raw.get(
                    DropOffComponent.CROSS_BOUNDARY_STAGGER.value, []
                ),
                component_penalties_raw.get(
                    DropOffComponent.DROP_AREA_BALANCE.value, []
                ),
            ]
            scaled_tiers = scale_lexicographic_tiers(tiers)
            scaled_penalties = []
            for tier in scaled_tiers:
                scaled_penalties.extend(tier)
            max_weight = max((weight for _, weight in scaled_penalties), default=0)
            max_obj = _objective_upper_bound(scaled_penalties)
            if max_obj > _MAX_SAFE_OBJ or max_weight > _MAX_COEFF:
                self.notes.append(
                    "Lexicographic scaling exceeds objective/coeff limits; using weighted sum."
                )
            else:
                penalties = list(scaled_penalties)
                component_penalties = {}
                var_to_component: Dict[int, str] = {}
                for comp, items in component_penalties_raw.items():
                    for var, _ in items:
                        var_to_component[id(var)] = comp
                for var, weight in penalties:
                    comp = var_to_component.get(id(var))
                    if comp is None:
                        continue
                    component_penalties.setdefault(comp, []).append((var, weight))

        component_penalties_for_scale = component_penalties
        pre_scale_weights = _component_effective_weights(component_penalties_for_scale)
        max_obj = _objective_upper_bound(penalties)
        if max_obj > _MAX_SAFE_OBJ:
            scale_num = _MAX_SAFE_OBJ
            scale_den = max_obj
            penalties = _scale_penalties(penalties, scale_num, scale_den)
            component_penalties = {}
            for comp, items in component_penalties_for_scale.items():
                component_penalties[comp] = _scale_penalties(
                    items, scale_num, scale_den
                )
            self.notes.append(
                "Drop-off weights scaled to avoid objective overflow."
            )
        post_scale_weights = _component_effective_weights(component_penalties)
        zeroed_components = [
            comp
            for comp, pre_weight in pre_scale_weights.items()
            if pre_weight > 0 and post_scale_weights.get(comp, 0) == 0
        ]
        if zeroed_components:
            self.notes.append(
                "Drop-off scaling reduced component weights to zero: "
                + ", ".join(sorted(zeroed_components))
                + "."
            )

        self.component_penalties = component_penalties
        self.strategy_id = strategy_id.value
        self.component_weights = post_scale_weights
        self.base_weight_raw = base_weight_raw
        self.base_weight_effective = base_weight
        if component_penalties:
            self.component_ids = list(component_penalties.keys())
        else:
            self.component_ids = [comp.value for comp in components]
        return penalties

    def apply_hard(self, model: cp_model.CpModel, vars, data, assumption=None) -> None:
        return None


__all__ = [
    "DropOffComponent",
    "DropOffStrategyId",
    "DropOffStrategyRule",
    "DEFAULT_STRATEGY_ID",
    "PROFILE_COMPONENTS",
    "normalize_strategy_id",
]
