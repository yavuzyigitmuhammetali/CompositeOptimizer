from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Set, Tuple

from ortools.sat.python import cp_model


ANGLE_STRINGS = ["0", "90", "+45", "-45"]
ANGLE_INDEX = {"0": 0, "90": 1, "+45": 2, "-45": 3}


def _normalize_angle_value(value) -> Optional[int]:
    if value is None:
        return None
    if isinstance(value, str):
        text = value.strip().upper()
        if text == "DROP":
            return None
        if text in ANGLE_INDEX:
            return ANGLE_INDEX[text]
        raise ValueError(f"Unknown angle value: {value}")
    if isinstance(value, int):
        if value == 0:
            return 0
        if value == 90:
            return 1
        if value == 45:
            return 2
        if value == -45:
            return 3
        raise ValueError(f"Unknown angle value: {value}")
    raise ValueError(f"Unsupported angle type: {type(value)}")


def _angle_to_str(index: int) -> str:
    return ANGLE_STRINGS[index]


def _bool_eq(model: cp_model.CpModel, left, right, name: str) -> cp_model.IntVar:
    eq = model.NewBoolVar(name)
    model.Add(left == right).OnlyEnforceIf(eq)
    model.Add(left != right).OnlyEnforceIf(eq.Not())
    return eq


def _bool_neq(model: cp_model.CpModel, left, right, name: str) -> cp_model.IntVar:
    ne = model.NewBoolVar(name)
    model.Add(left != right).OnlyEnforceIf(ne)
    model.Add(left == right).OnlyEnforceIf(ne.Not())
    return ne


def _bool_and(model: cp_model.CpModel, lits: Sequence, name: str) -> cp_model.IntVar:
    b = model.NewBoolVar(name)
    model.AddBoolAnd(lits).OnlyEnforceIf(b)
    model.AddBoolOr([lit.Not() for lit in lits] + [b])
    return b


def _bool_or(model: cp_model.CpModel, lits: Sequence, name: str) -> cp_model.IntVar:
    b = model.NewBoolVar(name)
    model.AddBoolOr(list(lits) + [b.Not()])
    for lit in lits:
        model.AddImplication(lit, b)
    return b


def _enforce_if(constraint: cp_model.Constraint, assumption) -> cp_model.Constraint:
    if assumption is not None:
        constraint.OnlyEnforceIf(assumption)
    return constraint


def _pct_to_fraction(value: Optional[float]) -> Optional[float]:
    if value is None:
        return None
    if value > 1.0:
        return value / 100.0
    return value


def _intvar_ub(var: cp_model.IntVar) -> int:
    domain = var.Proto().domain
    return domain[-1]


def scale_lexicographic_tiers(
    tiers: List[List[Tuple[cp_model.IntVar, int]]]
) -> List[List[Tuple[cp_model.IntVar, int]]]:
    scaled: List[List[Tuple[cp_model.IntVar, int]]] = [None] * len(tiers)
    lower_total = 0
    for idx in reversed(range(len(tiers))):
        factor = lower_total + 1
        scaled[idx] = [(var, weight * factor) for var, weight in tiers[idx]]
        max_sum = sum(weight * _intvar_ub(var) for var, weight in tiers[idx])
        lower_total += max_sum * factor
    return scaled


@dataclass
class RuleConfig:
    enabled: bool = True
    mode: str = "SOFT"
    weight: int = 1
    params: Dict = field(default_factory=dict)


class Rule:
    name = "Rule"
    supports_soft = True

    def __init__(self, config: RuleConfig):
        self.config = config

    def apply_hard(
        self,
        model: cp_model.CpModel,
        vars,
        data,
        assumption: Optional[cp_model.BoolVar] = None,
    ) -> None:
        raise NotImplementedError

    def add_soft(self, model: cp_model.CpModel, vars, data) -> List[Tuple[cp_model.IntVar, int]]:
        raise NotImplementedError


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


class BalanceRule(Rule):
    name = "Balance"

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        count_theta = vars["count_theta"]
        P = data["P"]
        plus_idx = ANGLE_INDEX["+45"]
        minus_idx = ANGLE_INDEX["-45"]
        for p in range(P):
            _enforce_if(
                model.Add(count_theta[p][plus_idx] == count_theta[p][minus_idx]),
                assumption,
            )

    def add_soft(self, model, vars, data):
        count_theta = vars["count_theta"]
        P = data["P"]
        plus_idx = ANGLE_INDEX["+45"]
        minus_idx = ANGLE_INDEX["-45"]
        penalties = []
        for p in range(P):
            max_t = data["T"][p]
            diff = model.NewIntVar(0, max_t, f"balance_diff_{p}")
            model.AddAbsEquality(
                diff, count_theta[p][plus_idx] - count_theta[p][minus_idx]
            )
            penalties.append((diff, self.config.weight))
        return penalties


class OrientationPercentageRule(Rule):
    name = "OrientationPercentage"

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        count_theta = vars["count_theta"]
        P = data["P"]
        min_pct = _pct_to_fraction(self.config.params.get("min_pct"))
        max_pct = _pct_to_fraction(self.config.params.get("max_pct"))
        special_max_raw = self.config.params.get("special_max_pct", {})
        special_max = {
            _normalize_angle_value(key): value
            for key, value in special_max_raw.items()
        }
        for p in range(P):
            t = data["T"][p]
            for a in range(4):
                max_pct_a = _pct_to_fraction(special_max.get(a, max_pct))
                if min_pct is not None:
                    min_count = int(math.ceil(min_pct * t))
                    _enforce_if(
                        model.Add(count_theta[p][a] >= min_count), assumption
                    )
                if max_pct_a is not None:
                    max_count = int(math.floor(max_pct_a * t))
                    _enforce_if(
                        model.Add(count_theta[p][a] <= max_count), assumption
                    )

    def add_soft(self, model, vars, data):
        count_theta = vars["count_theta"]
        P = data["P"]
        min_pct = _pct_to_fraction(self.config.params.get("min_pct"))
        max_pct = _pct_to_fraction(self.config.params.get("max_pct"))
        special_max_raw = self.config.params.get("special_max_pct", {})
        special_max = {
            _normalize_angle_value(key): value
            for key, value in special_max_raw.items()
        }
        penalties = []
        for p in range(P):
            t = data["T"][p]
            for a in range(4):
                max_pct_a = _pct_to_fraction(special_max.get(a, max_pct))
                if min_pct is not None:
                    min_count = int(math.ceil(min_pct * t))
                    under = model.NewIntVar(0, t, f"orient_under_{p}_{a}")
                    model.Add(count_theta[p][a] + under >= min_count)
                    penalties.append((under, self.config.weight))
                if max_pct_a is not None:
                    max_count = int(math.floor(max_pct_a * t))
                    over = model.NewIntVar(0, t, f"orient_over_{p}_{a}")
                    model.Add(count_theta[p][a] - over <= max_count)
                    penalties.append((over, self.config.weight))
        return penalties


class ExternalPliesRule(Rule):
    name = "ExternalPlies"

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        angle_is = vars["angle_is"]
        active = vars["active"]
        P = data["P"]
        R_full = data.get("R_full", data["R"])
        row_map = data.get("row_map_full_to_model", list(range(R_full)))
        plus_idx = ANGLE_INDEX["+45"]
        minus_idx = ANGLE_INDEX["-45"]
        for p in range(P):
            surface = []
            for r in range(R_full):
                r_idx = row_map[r]
                surf = model.NewBoolVar(f"surface_{p}_{r}")
                model.AddImplication(surf, active[r_idx][p])
                for t in range(r):
                    model.AddImplication(surf, active[row_map[t]][p].Not())
                surface.append(surf)
            _enforce_if(model.Add(sum(surface) == 1), assumption)
            for r in range(R_full):
                r_idx = row_map[r]
                is_pm = _bool_or(
                    model,
                    [angle_is[r_idx][plus_idx], angle_is[r_idx][minus_idx]],
                    f"pm45_surface_{p}_{r}",
                )
                _enforce_if(model.AddImplication(surface[r], is_pm), assumption)

    def add_soft(self, model, vars, data):
        angle_is = vars["angle_is"]
        active = vars["active"]
        next_is_k = vars.get("next_is_k")
        has_below = vars.get("has_below")
        P = data["P"]
        R_full = data.get("R_full", data["R"])
        row_map = data.get("row_map_full_to_model", list(range(R_full)))
        plus_idx = ANGLE_INDEX["+45"]
        minus_idx = ANGLE_INDEX["-45"]
        penalties = []
        for p in range(P):
            surface = []
            for r in range(R_full):
                r_idx = row_map[r]
                surf = model.NewBoolVar(f"surface_s_{p}_{r}")
                model.AddImplication(surf, active[r_idx][p])
                for t in range(r):
                    model.AddImplication(surf, active[row_map[t]][p].Not())
                surface.append(surf)
            model.Add(sum(surface) == 1)
            for r in range(R_full):
                r_idx = row_map[r]
                is_pm = _bool_or(
                    model,
                    [angle_is[r_idx][plus_idx], angle_is[r_idx][minus_idx]],
                    f"pm45_surface_s_{p}_{r}",
                )
                violation = _bool_and(
                    model,
                    [surface[r], is_pm.Not()],
                    f"ext_ply_violation_{p}_{r}",
                )
                penalties.append((violation, self.config.weight))
            if next_is_k is None or has_below is None:
                continue
            for r in range(R_full):
                r_idx = row_map[r]
                if has_below[r][p] is None:
                    continue
                surface_pm = _bool_and(
                    model,
                    [
                        surface[r],
                        _bool_or(
                            model,
                            [angle_is[r_idx][plus_idx], angle_is[r_idx][minus_idx]],
                            f"surface_pm45_{p}_{r}",
                        ),
                    ],
                    f"surface_pm_{p}_{r}",
                )
                good_pairs = []
                for k in range(r + 1, R_full):
                    adj = next_is_k[r][k][p]
                    if adj is None:
                        continue
                    k_idx = row_map[k]
                    good = _bool_and(
                        model,
                        [adj, angle_is[r_idx][plus_idx], angle_is[k_idx][minus_idx]],
                        f"surface_pair_good_{p}_{r}_{k}",
                    )
                    good_pairs.append(good)
                if not good_pairs:
                    continue
                good_any = _bool_or(
                    model, good_pairs, f"surface_pair_good_any_{p}_{r}"
                )
                needs_pair = _bool_and(
                    model, [surface_pm, has_below[r][p]], f"surface_pair_need_{p}_{r}"
                )
                pref_violation = _bool_and(
                    model,
                    [needs_pair, good_any.Not()],
                    f"surface_pair_violation_{p}_{r}",
                )
                penalties.append((pref_violation, self.config.weight))
        return penalties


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


class MaxGroupingRule(Rule):
    name = "MaxGrouping"
    supports_soft = False

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        angle = vars["angle"]
        active = vars["active"]
        R = data["R"]
        R_full = data.get("R_full", R)
        row_map = data.get("row_map_full_to_model")
        P = data["P"]
        max_group = int(self.config.params.get("max_group", 3))
        use_linear = bool(self.config.params.get("assumption_friendly", False))
        if use_linear:
            self._apply_grouping_linear(
                model,
                vars,
                data,
                max_group,
                assumption,
            )
            return
        drop_symbol = 4
        start_state, accept_states, transitions = _build_group_automaton(max_group, drop_symbol)
        for p in range(P):
            symbols = []
            for r in range(R_full):
                r_idx = row_map[r] if row_map else r
                sym = model.NewIntVar(0, drop_symbol, f"sym_{r}_{p}")
                model.Add(sym == drop_symbol).OnlyEnforceIf(active[r_idx][p].Not())
                model.Add(sym == angle[r_idx]).OnlyEnforceIf(active[r_idx][p])
                symbols.append(sym)
            _enforce_if(
                model.AddAutomaton(symbols, start_state, accept_states, transitions),
                assumption,
            )

    def add_soft(self, model, vars, data):
        return []

    def _apply_grouping_linear(
        self,
        model: cp_model.CpModel,
        vars,
        data,
        max_group: int,
        assumption=None,
    ) -> None:
        next_is_k = vars.get("next_is_k")
        if next_is_k is None:
            raise ValueError("Grouping linearization requires adjacency variables.")
        angle = vars["angle"]
        active = vars["active"]
        R_full = data["R_full"]
        row_map = data.get("row_map_full_to_model", list(range(R_full)))
        P = data["P"]
        for p in range(P):
            run = [
                model.NewIntVar(0, max_group, f"group_run_{p}_{r}")
                for r in range(R_full)
            ]
            for r in range(R_full):
                r_idx = row_map[r]
                run_nexts = []
                for k in range(r + 1, R_full):
                    adj = next_is_k[r][k][p]
                    if adj is None:
                        continue
                    k_idx = row_map[k]
                    same_angle = _bool_eq(
                        model,
                        angle[r_idx],
                        angle[k_idx],
                        f"group_same_{p}_{r}_{k}",
                    )
                    same_adj = _bool_and(
                        model, [adj, same_angle], f"group_same_adj_{p}_{r}_{k}"
                    )
                    run_next = model.NewIntVar(
                        0, max_group, f"group_run_next_{p}_{r}_{k}"
                    )
                    _enforce_if(model.Add(run_next <= run[k]), assumption)
                    _enforce_if(
                        model.Add(run_next <= max_group * same_adj), assumption
                    )
                    _enforce_if(
                        model.Add(run_next >= run[k] - max_group * (1 - same_adj)),
                        assumption,
                    )
                    run_nexts.append(run_next)
                _enforce_if(
                    model.Add(run[r] == active[r_idx][p] + sum(run_nexts)),
                    assumption,
                )
                _enforce_if(model.Add(run[r] <= max_group), assumption)


def _build_group_automaton(
    max_group: int, drop_symbol: int
) -> Tuple[int, List[int], List[Tuple[int, int, int]]]:
    start_state = 0

    def state(angle: int, run_len: int) -> int:
        return 1 + angle * max_group + (run_len - 1)

    num_states = 1 + 4 * max_group
    accept_states = list(range(num_states))
    transitions = []
    transitions.append((start_state, drop_symbol, start_state))
    for a in range(4):
        transitions.append((start_state, a, state(a, 1)))
    for a in range(4):
        for run in range(1, max_group + 1):
            s = state(a, run)
            transitions.append((s, drop_symbol, s))
            for b in range(4):
                if b == a:
                    if run < max_group:
                        transitions.append((s, b, state(a, run + 1)))
                else:
                    transitions.append((s, b, state(b, 1)))
    return start_state, accept_states, transitions


class CouplingRule(Rule):
    name = "Coupling"

    def add_soft(self, model, vars, data):
        angle_is = vars["angle_is"]
        active = vars["active"]
        next_is_k = vars.get("next_is_k")
        R = data["R"]
        R_full = data.get("R_full", R)
        row_map = data.get("row_map_full_to_model")
        band_k = data.get("adjacency_band_k")
        P = data["P"]
        plus_idx = ANGLE_INDEX["+45"]
        minus_idx = ANGLE_INDEX["-45"]
        penalties = []
        def in_band(idx: int) -> bool:
            if band_k is None:
                return True
            return idx < band_k or idx >= R_full - band_k
        for p in range(P):
            if next_is_k is None:
                for r in range(R - 1):
                    pair_active = _bool_and(
                        model,
                        [active[r][p], active[r + 1][p]],
                        f"pair_active_{p}_{r}",
                    )
                    case1 = _bool_and(
                        model,
                        [angle_is[r][plus_idx], angle_is[r + 1][minus_idx]],
                        f"couple_case1_{p}_{r}",
                    )
                    case2 = _bool_and(
                        model,
                        [angle_is[r][minus_idx], angle_is[r + 1][plus_idx]],
                        f"couple_case2_{p}_{r}",
                    )
                    pair_good = _bool_or(
                        model, [case1, case2], f"couple_good_{p}_{r}"
                    )
                    violation = _bool_and(
                        model,
                        [pair_active, pair_good.Not()],
                        f"couple_violation_{p}_{r}",
                    )
                    penalties.append((violation, self.config.weight))
            else:
                for r in range(R_full - 1):
                    if not in_band(r):
                        continue
                    for k in range(r + 1, R_full):
                        if not in_band(k):
                            continue
                        adj = next_is_k[r][k][p]
                        if adj is None:
                            continue
                        r_idx = row_map[r] if row_map else r
                        k_idx = row_map[k] if row_map else k
                        case1 = _bool_and(
                            model,
                            [angle_is[r_idx][plus_idx], angle_is[k_idx][minus_idx]],
                            f"couple_case1_{p}_{r}_{k}",
                        )
                        case2 = _bool_and(
                            model,
                            [angle_is[r_idx][minus_idx], angle_is[k_idx][plus_idx]],
                            f"couple_case2_{p}_{r}_{k}",
                        )
                        pair_good = _bool_or(
                            model, [case1, case2], f"couple_good_{p}_{r}_{k}"
                        )
                        violation = _bool_and(
                            model,
                            [adj, pair_good.Not()],
                            f"couple_violation_{p}_{r}_{k}",
                        )
                        penalties.append((violation, self.config.weight))
        return penalties

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        return None


class InterlaminarShearRule(Rule):
    name = "InterlaminarShear"

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        angle_is = vars["angle_is"]
        active = vars["active"]
        next_is_k = vars.get("next_is_k")
        R = data["R"]
        R_full = data.get("R_full", R)
        row_map = data.get("row_map_full_to_model")
        band_k = data.get("adjacency_band_k")
        P = data["P"]
        idx0 = ANGLE_INDEX["0"]
        idx90 = ANGLE_INDEX["90"]
        def in_band(idx: int) -> bool:
            if band_k is None:
                return True
            return idx < band_k or idx >= R_full - band_k
        for p in range(P):
            if next_is_k is None:
                for r in range(R - 1):
                    pair_active = _bool_and(
                        model,
                        [active[r][p], active[r + 1][p]],
                        f"pair_active_h_{p}_{r}",
                    )
                    case1 = _bool_and(
                        model,
                        [angle_is[r][idx0], angle_is[r + 1][idx90]],
                        f"shear_case1_{p}_{r}",
                    )
                    case2 = _bool_and(
                        model,
                        [angle_is[r][idx90], angle_is[r + 1][idx0]],
                        f"shear_case2_{p}_{r}",
                    )
                    bad = _bool_or(model, [case1, case2], f"shear_bad_{p}_{r}")
                    violation = _bool_and(
                        model, [pair_active, bad], f"shear_violation_{p}_{r}"
                    )
                    _enforce_if(model.Add(violation == 0), assumption)
            else:
                for r in range(R_full - 1):
                    if not in_band(r):
                        continue
                    for k in range(r + 1, R_full):
                        if not in_band(k):
                            continue
                        adj = next_is_k[r][k][p]
                        if adj is None:
                            continue
                        r_idx = row_map[r] if row_map else r
                        k_idx = row_map[k] if row_map else k
                        case1 = _bool_and(
                            model,
                            [angle_is[r_idx][idx0], angle_is[k_idx][idx90]],
                            f"shear_case1_{p}_{r}_{k}",
                        )
                        case2 = _bool_and(
                            model,
                            [angle_is[r_idx][idx90], angle_is[k_idx][idx0]],
                            f"shear_case2_{p}_{r}_{k}",
                        )
                        bad = _bool_or(
                            model, [case1, case2], f"shear_bad_{p}_{r}_{k}"
                        )
                        violation = _bool_and(
                            model, [adj, bad], f"shear_violation_{p}_{r}_{k}"
                        )
                        _enforce_if(model.Add(violation == 0), assumption)

    def add_soft(self, model, vars, data):
        angle_is = vars["angle_is"]
        active = vars["active"]
        next_is_k = vars.get("next_is_k")
        R = data["R"]
        R_full = data.get("R_full", R)
        row_map = data.get("row_map_full_to_model")
        band_k = data.get("adjacency_band_k")
        P = data["P"]
        idx0 = ANGLE_INDEX["0"]
        idx90 = ANGLE_INDEX["90"]
        penalties = []
        def in_band(idx: int) -> bool:
            if band_k is None:
                return True
            return idx < band_k or idx >= R_full - band_k
        for p in range(P):
            if next_is_k is None:
                for r in range(R - 1):
                    pair_active = _bool_and(
                        model,
                        [active[r][p], active[r + 1][p]],
                        f"pair_active_s_{p}_{r}",
                    )
                    case1 = _bool_and(
                        model,
                        [angle_is[r][idx0], angle_is[r + 1][idx90]],
                        f"shear_case1s_{p}_{r}",
                    )
                    case2 = _bool_and(
                        model,
                        [angle_is[r][idx90], angle_is[r + 1][idx0]],
                        f"shear_case2s_{p}_{r}",
                    )
                    bad = _bool_or(
                        model, [case1, case2], f"shear_bad_s_{p}_{r}"
                    )
                    violation = _bool_and(
                        model, [pair_active, bad], f"shear_violation_s_{p}_{r}"
                    )
                    penalties.append((violation, self.config.weight))
            else:
                for r in range(R_full - 1):
                    if not in_band(r):
                        continue
                    for k in range(r + 1, R_full):
                        if not in_band(k):
                            continue
                        adj = next_is_k[r][k][p]
                        if adj is None:
                            continue
                        r_idx = row_map[r] if row_map else r
                        k_idx = row_map[k] if row_map else k
                        case1 = _bool_and(
                            model,
                            [angle_is[r_idx][idx0], angle_is[k_idx][idx90]],
                            f"shear_case1s_{p}_{r}_{k}",
                        )
                        case2 = _bool_and(
                            model,
                            [angle_is[r_idx][idx90], angle_is[k_idx][idx0]],
                            f"shear_case2s_{p}_{r}_{k}",
                        )
                        bad = _bool_or(
                            model, [case1, case2], f"shear_bad_s_{p}_{r}_{k}"
                        )
                        violation = _bool_and(
                            model, [adj, bad], f"shear_violation_s_{p}_{r}_{k}"
                        )
                        penalties.append((violation, self.config.weight))
        return penalties


class DropOffUniformRule(Rule):
    name = "DropOffUniform"

    def add_soft(self, model, vars, data):
        drop = vars["drop"]
        R = data["R"]
        R_full = data.get("R_full", R)
        row_map = data.get("row_map_full_to_model", list(range(R)))
        P = data["P"]
        window = int(self.config.params.get("window", 3))
        threshold = int(self.config.params.get("k", 1))
        penalties = []
        for p in range(P - 1):
            drop_events = []
            for r in range(R_full):
                r_idx = row_map[r]
                ev = _bool_and(
                    model,
                    [vars["active"][r_idx][p], vars["active"][r_idx][p + 1].Not()],
                    f"drop_event_{r}_{p}",
                )
                drop_events.append(ev)
            for start in range(R_full - window + 1):
                window_drops = drop_events[start : start + window]
                drop_count = model.NewIntVar(
                    0, window, f"drop_count_{p}_{start}"
                )
                model.Add(drop_count == sum(window_drops))
                excess = model.NewIntVar(0, window, f"drop_excess_{p}_{start}")
                model.Add(excess >= drop_count - threshold)
                penalties.append((excess, self.config.weight))
        return penalties

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        return None


@dataclass
class SSTSolution:
    status: str
    objective_value: Optional[int]
    grid: List[List[str]]
    rule_report: Dict[str, Dict[str, int]]
    notes: Dict[str, str] = field(default_factory=dict)
    infeasible_assumptions: List[str] = field(default_factory=list)
    stats: Dict[str, int] = field(default_factory=dict)
    stage_reports: List[Dict[str, object]] = field(default_factory=list)


class SSTProblem:
    def __init__(
        self,
        T: Sequence[int],
        locks: Optional[Dict[Tuple[int, int], object]] = None,
        targets: Optional[Sequence[object]] = None,
        rules: Optional[List[Rule]] = None,
        time_limit_s: Optional[float] = None,
        num_search_workers: int = 8,
        lexicographic_tiers: Optional[List[List[str]]] = None,
        use_half_laminate: bool = True,
        random_seed: int = 1,
    ):
        self.T = list(T)
        self.P = len(self.T)
        self.R_full = max(self.T) if self.T else 0
        self.locks = locks or {}
        self.targets = self._normalize_targets(targets)
        self.rules = rules or []
        self.time_limit_s = time_limit_s
        self.num_search_workers = num_search_workers
        self.lexicographic_tiers = lexicographic_tiers
        self.use_half_laminate = use_half_laminate
        self.random_seed = random_seed

    def _normalize_targets(self, targets: Optional[Sequence[object]]) -> List[List[int]]:
        if targets is None:
            return [[0, 0, 0, 0] for _ in range(self.P)]
        if len(targets) != self.P:
            raise ValueError("targets length must match panel count")
        normalized = []
        for entry in targets:
            if isinstance(entry, dict):
                counts = [0, 0, 0, 0]
                for key, val in entry.items():
                    idx = _normalize_angle_value(key)
                    if idx is None:
                        raise ValueError("DROP not allowed in targets")
                    counts[idx] = int(val)
                normalized.append(counts)
            else:
                if len(entry) != 4:
                    raise ValueError("targets entries must have 4 values")
                normalized.append([int(v) for v in entry])
        return normalized

    def _is_heavy_rule(self, rule: Rule) -> bool:
        return isinstance(rule, (RegularDistributionRule, CouplingRule, InterlaminarShearRule))

    def _rules_for_stage(self, stage: str, rules: Sequence[Rule]) -> List[Rule]:
        stage = stage.lower()
        filtered = []
        for rule in rules:
            if not rule.config.enabled:
                continue
            mode = rule.config.mode.upper()
            if stage == "feasible":
                if mode == "HARD":
                    filtered.append(rule)
            elif stage == "optimize_core":
                if mode == "HARD":
                    filtered.append(rule)
                elif mode == "SOFT" and not self._is_heavy_rule(rule):
                    filtered.append(rule)
            elif stage == "polish":
                filtered.append(rule)
            else:
                raise ValueError(f"Unknown stage: {stage}")
        return filtered

    def _symmetry_hard_enabled(self, rules: Sequence[Rule]) -> bool:
        for rule in rules:
            if (
                isinstance(rule, SymmetryRule)
                and rule.config.enabled
                and rule.config.mode.upper() == "HARD"
            ):
                return True
        return False

    def _build_polish_lexicographic_tiers(
        self, rules: Sequence[Rule]
    ) -> List[List[str]]:
        soft_names = []
        for rule in rules:
            if not rule.config.enabled:
                continue
            if rule.config.mode.upper() != "SOFT":
                continue
            if not rule.supports_soft:
                continue
            soft_names.append(rule.name)
        tier1 = ["InterlaminarShear"] if "InterlaminarShear" in soft_names else []
        tier2 = ["Coupling"] if "Coupling" in soft_names else []
        tier3 = []
        if "RegularDistribution" in soft_names:
            tier3.append("RegularDistribution")
        for name in soft_names:
            if name in ("InterlaminarShear", "Coupling", "RegularDistribution"):
                continue
            tier3.append(name)
        return [tier1, tier2, tier3]

    def _row_context(self, half_laminate: bool) -> Dict:
        if not half_laminate:
            return {
                "R_model": self.R_full,
                "R_full": self.R_full,
                "row_weights": [1] * self.R_full,
                "row_map_full_to_model": list(range(self.R_full)),
            }
        R_model = (self.R_full + 1) // 2
        row_weights = [2] * R_model
        if self.R_full % 2 == 1:
            row_weights[-1] = 1
        row_map = []
        for r in range(self.R_full):
            if r < R_model:
                row_map.append(r)
            else:
                row_map.append(self.R_full - 1 - r)
        return {
            "R_model": R_model,
            "R_full": self.R_full,
            "row_weights": row_weights,
            "row_map_full_to_model": row_map,
        }

    def _collect_model_stats(self, model: cp_model.CpModel) -> Dict[str, int]:
        vars_proto = model.Proto().variables
        bool_count = 0
        for var in vars_proto:
            if len(var.domain) == 2 and var.domain[0] == 0 and var.domain[1] == 1:
                bool_count += 1
        total = len(vars_proto)
        return {"vars_total": total, "vars_bool": bool_count, "vars_int": total - bool_count}

    def solve_staged(
        self,
        stages: Optional[List[str]] = None,
        hints: Optional[Dict] = None,
        use_lns_in_polish: bool = False,
        time_limits: Optional[Dict[str, float]] = None,
        adjacency_band_k: Optional[int] = None,
        collect_stage_stats: bool = False,
        interlaminar_total_delta: int = 6,
    ) -> SSTSolution:
        stages = stages or ["feasible", "optimize_core", "polish"]
        stage_notes = {}
        stage_reports: List[Dict[str, object]] = []
        best_solution = None
        current_hint = hints
        for stage in stages:
            rules_stage = self._rules_for_stage(stage, self.rules)
            hard_interlaminar = any(
                isinstance(rule, InterlaminarShearRule)
                and rule.config.enabled
                and rule.config.mode.upper() == "HARD"
                for rule in rules_stage
            )
            band_for_stage = (
                adjacency_band_k
                if stage == "polish" or hard_interlaminar
                else None
            )
            soft_interlaminar = any(
                isinstance(rule, InterlaminarShearRule)
                and rule.config.enabled
                and rule.config.mode.upper() == "SOFT"
                for rule in rules_stage
            )
            start = time.perf_counter()
            if stage == "polish" and soft_interlaminar:
                sol = self._solve_polish_lexi_multi(
                    hints=current_hint,
                    explain_infeasibility=(stage == stages[0]),
                    time_limit_s=(time_limits or {}).get(stage),
                    adjacency_band_k=band_for_stage,
                    collect_stats=collect_stage_stats,
                    use_lns=use_lns_in_polish and stage == "polish",
                    interlaminar_total_delta=interlaminar_total_delta,
                )
            else:
                sol = self.solve(
                    hints=current_hint,
                    explain_infeasibility=(stage == stages[0]),
                    stage=stage,
                    use_lns=use_lns_in_polish and stage == "polish",
                    time_limit_s=(time_limits or {}).get(stage),
                    adjacency_band_k=band_for_stage,
                    collect_stats=collect_stage_stats,
                )
            if stage == "polish" and sol.status not in ("OPTIMAL", "FEASIBLE"):
                if current_hint and "grid" in current_hint:
                    sol = self.solve(
                        hints=None,
                        explain_infeasibility=False,
                        stage=stage,
                        use_lns=False,
                        time_limit_s=(time_limits or {}).get(stage),
                        adjacency_band_k=band_for_stage,
                        collect_stats=collect_stage_stats,
                        fixed_grid=current_hint["grid"],
                    )
            runtime = time.perf_counter() - start
            stage_notes[f"stage_{stage}_status"] = sol.status
            stage_notes[f"stage_{stage}_objective"] = sol.objective_value
            stage_reports.append(
                {
                    "stage": stage,
                    "status": sol.status,
                    "runtime_s": runtime,
                    "objective": sol.objective_value,
                    "rule_report": sol.rule_report,
                    "stats": sol.stats,
                }
            )
            if sol.status in ("OPTIMAL", "FEASIBLE"):
                best_solution = sol
                current_hint = {"grid": sol.grid}
        if best_solution is None:
            return sol
        best_solution.notes.update(stage_notes)
        best_solution.notes["staged"] = "true"
        best_solution.stage_reports = stage_reports
        return best_solution

    def _solve_polish_lexi_multi(
        self,
        hints: Optional[Dict],
        explain_infeasibility: bool,
        time_limit_s: Optional[float],
        adjacency_band_k: Optional[int],
        collect_stats: bool,
        use_lns: bool,
        interlaminar_total_delta: int,
    ) -> SSTSolution:
        rules_stage = self._rules_for_stage("polish", self.rules)
        soft_names = []
        for rule in rules_stage:
            if not rule.config.enabled:
                continue
            if rule.config.mode.upper() != "SOFT":
                continue
            if not rule.supports_soft:
                continue
            soft_names.append(rule.name)
        if "InterlaminarShear" not in soft_names:
            return self.solve(
                hints=hints,
                explain_infeasibility=explain_infeasibility,
                stage="polish",
                use_lns=use_lns,
                time_limit_s=time_limit_s,
                adjacency_band_k=adjacency_band_k,
                collect_stats=collect_stats,
            )

        notes: Dict[str, str] = {}

        def solve_with_retry(
            *,
            require_optimal: bool,
            **kwargs,
        ) -> SSTSolution:
            sol = self.solve(**kwargs)
            if sol.status in ("OPTIMAL", "FEASIBLE"):
                if not require_optimal or sol.status == "OPTIMAL":
                    return sol
            if time_limit_s is None:
                return sol
            retry_limit = max(float(time_limit_s), 2.0)
            if retry_limit <= float(time_limit_s) + 1e-9:
                return sol
            return self.solve(**{**kwargs, "time_limit_s": retry_limit})

        sol_band, ib_star, sol_total, it_star = self._compute_interlaminar_optima(
            solve_with_retry=solve_with_retry,
            explain_infeasibility=explain_infeasibility,
            time_limit_s=time_limit_s,
            adjacency_band_k=adjacency_band_k,
        )
        if sol_band is None:
            return sol_total
        if ib_star is None:
            return sol_band
        notes["eps_ib"] = str(ib_star)

        if sol_total is None or it_star is None:
            return self._evaluate_fixed_solution(
                sol_band.grid,
                adjacency_band_k=adjacency_band_k,
                collect_stats=collect_stats,
                notes=notes,
            )
        notes["eps_it"] = str(it_star)
        total_bound = it_star + max(0, int(interlaminar_total_delta))
        notes["eps_total_bound"] = str(total_bound)

        sol_final = self._solve_polish_epsilon_delta(
            solve_with_retry=solve_with_retry,
            hints={"grid": sol_total.grid} if sol_total.grid else hints,
            explain_infeasibility=False,
            time_limit_s=time_limit_s,
            adjacency_band_k=adjacency_band_k,
            collect_stats=collect_stats,
            use_lns=use_lns,
            soft_names=soft_names,
            ib_star=ib_star,
            total_bound=total_bound,
        )
        if sol_final is None or sol_final.status not in ("OPTIMAL", "FEASIBLE"):
            return self._evaluate_fixed_solution(
                sol_total.grid,
                adjacency_band_k=adjacency_band_k,
                collect_stats=collect_stats,
                notes=notes,
            )
        sol_final.notes.update(notes)
        return sol_final

    def _compute_interlaminar_optima(
        self,
        *,
        solve_with_retry,
        explain_infeasibility: bool,
        time_limit_s: Optional[float],
        adjacency_band_k: Optional[int],
    ) -> Tuple[Optional[SSTSolution], Optional[int], Optional[SSTSolution], Optional[int]]:
        sol_band = solve_with_retry(
            require_optimal=True,
            hints=None,
            explain_infeasibility=explain_infeasibility,
            stage="polish",
            use_lns=False,
            time_limit_s=time_limit_s,
            adjacency_band_k=adjacency_band_k,
            collect_stats=False,
            objective_rule_names=["InterlaminarShear"],
            objective_use_count={"InterlaminarShear"},
            include_soft_rules={"InterlaminarShear"},
        )
        if sol_band.status not in ("OPTIMAL", "FEASIBLE"):
            return sol_band, None, None, None
        ib_star = sol_band.rule_report.get("InterlaminarShear", {}).get("count", 0)

        fallback_total = self.solve(
            hints=None,
            explain_infeasibility=False,
            stage="polish",
            use_lns=False,
            time_limit_s=time_limit_s,
            adjacency_band_k=adjacency_band_k,
            collect_stats=False,
            fixed_grid=sol_band.grid,
            objective_rule_names=["InterlaminarShearTotal"],
            objective_use_count={"InterlaminarShearTotal"},
            include_soft_rules={"InterlaminarShear"},
        )
        best_total = fallback_total.rule_report.get("InterlaminarShearTotal", {}).get(
            "count", 0
        )
        best_grid = sol_band.grid

        sol_total = solve_with_retry(
            require_optimal=True,
            hints={"grid": sol_band.grid},
            explain_infeasibility=False,
            stage="polish",
            use_lns=False,
            time_limit_s=time_limit_s,
            adjacency_band_k=adjacency_band_k,
            collect_stats=False,
            objective_rule_names=["InterlaminarShearTotal"],
            objective_use_count={"InterlaminarShearTotal"},
            penalty_equalities={"InterlaminarShear": ib_star},
            include_soft_rules={"InterlaminarShear"},
        )
        if sol_total.status in ("OPTIMAL", "FEASIBLE") and sol_total.grid:
            it_star = sol_total.rule_report.get("InterlaminarShearTotal", {}).get(
                "count", best_total
            )
            if it_star < best_total:
                best_total = it_star
                best_grid = sol_total.grid
            return sol_band, ib_star, sol_total, best_total
        return sol_band, ib_star, fallback_total, best_total

    def _solve_polish_epsilon_delta(
        self,
        *,
        solve_with_retry,
        hints: Optional[Dict],
        explain_infeasibility: bool,
        time_limit_s: Optional[float],
        adjacency_band_k: Optional[int],
        collect_stats: bool,
        use_lns: bool,
        soft_names: List[str],
        ib_star: int,
        total_bound: int,
    ) -> Optional[SSTSolution]:
        objective_order = [
            "ExternalPlies",
            "DropOffUniform",
            "Coupling",
            "RegularDistribution",
        ]
        objective_names = [name for name in objective_order if name in soft_names]
        include_set = {"InterlaminarShear"} | set(objective_names)
        if not objective_names:
            return None
        final_hints = hints if hints else None
        return solve_with_retry(
            require_optimal=False,
            hints=final_hints,
            explain_infeasibility=explain_infeasibility,
            stage="polish",
            use_lns=use_lns,
            time_limit_s=time_limit_s,
            adjacency_band_k=adjacency_band_k,
            collect_stats=collect_stats,
            objective_rule_names=objective_names,
            penalty_equalities={"InterlaminarShear": ib_star},
            penalty_upper_bounds={"InterlaminarShearTotal": total_bound},
            include_soft_rules=include_set,
        )

    def _evaluate_fixed_solution(
        self,
        grid: List[List[str]],
        adjacency_band_k: Optional[int],
        collect_stats: bool,
        notes: Optional[Dict[str, str]] = None,
    ) -> SSTSolution:
        sol = self.solve(
            hints=None,
            explain_infeasibility=False,
            stage="polish",
            use_lns=False,
            time_limit_s=None,
            adjacency_band_k=adjacency_band_k,
            collect_stats=collect_stats,
            fixed_grid=grid,
        )
        if notes:
            sol.notes.update(notes)
        return sol

    def _build_interlaminar_total_penalties(
        self,
        model: cp_model.CpModel,
        vars,
        data,
        weight: int,
    ) -> List[Tuple[cp_model.IntVar, int]]:
        angle_is = vars["angle_is"]
        active = vars["active"]
        next_is_k = vars.get("next_is_k")
        R = data["R"]
        R_full = data.get("R_full", R)
        row_map = data.get("row_map_full_to_model")
        P = data["P"]
        idx0 = ANGLE_INDEX["0"]
        idx90 = ANGLE_INDEX["90"]
        penalties = []
        for p in range(P):
            if next_is_k is None:
                for r in range(R - 1):
                    pair_active = _bool_and(
                        model,
                        [active[r][p], active[r + 1][p]],
                        f"pair_active_total_{p}_{r}",
                    )
                    case1 = _bool_and(
                        model,
                        [angle_is[r][idx0], angle_is[r + 1][idx90]],
                        f"shear_total_case1_{p}_{r}",
                    )
                    case2 = _bool_and(
                        model,
                        [angle_is[r][idx90], angle_is[r + 1][idx0]],
                        f"shear_total_case2_{p}_{r}",
                    )
                    bad = _bool_or(
                        model, [case1, case2], f"shear_total_bad_{p}_{r}"
                    )
                    violation = _bool_and(
                        model,
                        [pair_active, bad],
                        f"shear_total_violation_{p}_{r}",
                    )
                    penalties.append((violation, weight))
            else:
                for r in range(R_full - 1):
                    for k in range(r + 1, R_full):
                        adj = next_is_k[r][k][p]
                        if adj is None:
                            continue
                        r_idx = row_map[r] if row_map else r
                        k_idx = row_map[k] if row_map else k
                        case1 = _bool_and(
                            model,
                            [angle_is[r_idx][idx0], angle_is[k_idx][idx90]],
                            f"shear_total_case1_{p}_{r}_{k}",
                        )
                        case2 = _bool_and(
                            model,
                            [angle_is[r_idx][idx90], angle_is[k_idx][idx0]],
                            f"shear_total_case2_{p}_{r}_{k}",
                        )
                        bad = _bool_or(
                            model, [case1, case2], f"shear_total_bad_{p}_{r}_{k}"
                        )
                        violation = _bool_and(
                            model,
                            [adj, bad],
                            f"shear_total_violation_{p}_{r}_{k}",
                        )
                        penalties.append((violation, weight))
        return penalties

    def solve(
        self,
        hints: Optional[Dict] = None,
        explain_infeasibility: bool = True,
        stage: Optional[str] = None,
        collect_stats: bool = False,
        use_lns: bool = False,
        time_limit_s: Optional[float] = None,
        adjacency_band_k: Optional[int] = None,
        fixed_grid: Optional[List[List[str]]] = None,
        lexicographic_tiers: Optional[List[List[str]]] = None,
        objective_rule_names: Optional[List[str]] = None,
        objective_use_count: Optional[Set[str]] = None,
        penalty_equalities: Optional[Dict[str, int]] = None,
        include_soft_rules: Optional[Set[str]] = None,
        penalty_upper_bounds: Optional[Dict[str, int]] = None,
    ) -> SSTSolution:
        stage_name = (stage or "polish").lower()
        rules_stage = self._rules_for_stage(stage_name, self.rules)
        if include_soft_rules is not None:
            filtered = []
            for rule in rules_stage:
                if (
                    rule.config.mode.upper() == "SOFT"
                    and rule.supports_soft
                    and rule.name not in include_soft_rules
                ):
                    continue
                filtered.append(rule)
            rules_stage = filtered
        symmetry_hard = self._symmetry_hard_enabled(rules_stage)
        half_laminate = self.use_half_laminate and symmetry_hard
        row_ctx = self._row_context(half_laminate)

        rules_to_apply = []
        symmetry_elided = False
        for rule in rules_stage:
            if (
                half_laminate
                and isinstance(rule, SymmetryRule)
                and rule.config.mode.upper() == "HARD"
            ):
                symmetry_elided = True
                continue
            rules_to_apply.append(rule)

        model = cp_model.CpModel()
        data = {
            "T": self.T,
            "P": self.P,
            "R": row_ctx["R_model"],
            "R_full": row_ctx["R_full"],
            "row_weights": row_ctx["row_weights"],
            "row_map_full_to_model": row_ctx["row_map_full_to_model"],
            "half_laminate": half_laminate,
            "locks": self.locks,
            "targets": self.targets,
        }
        vars = self._build_variables(model, data)
        adjacency_full = any(
            isinstance(rule, MaxGroupingRule)
            and rule.config.params.get("assumption_friendly", False)
            for rule in rules_to_apply
        )
        data["adjacency_band_k"] = adjacency_band_k
        data["adjacency_full"] = adjacency_full
        needs_total = False
        if objective_rule_names and "InterlaminarShearTotal" in objective_rule_names:
            needs_total = True
        if penalty_equalities and "InterlaminarShearTotal" in penalty_equalities:
            needs_total = True
        if penalty_upper_bounds and "InterlaminarShearTotal" in penalty_upper_bounds:
            needs_total = True
        if self._needs_adjacency(rules_to_apply) or needs_total:
            vars.update(self._build_adjacency(model, vars, data))

        assumption_labels: Dict[int, str] = {}

        def add_assumption(label: str) -> cp_model.BoolVar:
            lit = model.NewBoolVar(f"assume_{len(assumption_labels)}")
            model.AddAssumption(lit)
            assumption_labels[lit.Index()] = label
            return lit

        assumption_fn = add_assumption if explain_infeasibility else None

        self._add_core_constraints(model, vars, data, assumption_fn)
        if fixed_grid is not None:
            self._apply_fixed_grid(model, vars, data, fixed_grid)
        else:
            self._apply_hints(model, vars, hints or {}, data)

        penalty_map: Dict[str, List[Tuple[cp_model.IntVar, int]]] = {}
        notes: Dict[str, str] = {}

        for rule in rules_to_apply:
            if not rule.config.enabled:
                continue
            mode = rule.config.mode.upper()
            if mode == "HARD":
                assumption = None
                if assumption_fn is not None:
                    if isinstance(rule, MaxGroupingRule) and not rule.config.params.get(
                        "assumption_friendly", False
                    ):
                        notes.setdefault(
                            rule.name,
                            "Assumptions not supported for automaton constraints.",
                        )
                    else:
                        assumption = add_assumption(f"hard_rule:{rule.name}")
                rule.apply_hard(model, vars, data, assumption)
                penalty_map[rule.name] = []
            elif mode == "SOFT":
                if not rule.supports_soft:
                    assumption = None
                    if assumption_fn is not None:
                        if isinstance(rule, MaxGroupingRule) and not rule.config.params.get(
                            "assumption_friendly", False
                        ):
                            notes.setdefault(
                                rule.name,
                                "Assumptions not supported for automaton constraints.",
                            )
                        else:
                            assumption = add_assumption(f"hard_rule:{rule.name}")
                    rule.apply_hard(model, vars, data, assumption)
                    if rule.name in notes:
                        notes[rule.name] = (
                            f"{notes[rule.name]} SOFT not supported; enforced as HARD."
                        )
                    else:
                        notes[rule.name] = "SOFT not supported; enforced as HARD."
                    penalty_map[rule.name] = []
                else:
                    penalty_map[rule.name] = rule.add_soft(model, vars, data)
            else:
                raise ValueError(f"Unknown rule mode: {rule.config.mode}")

        if symmetry_elided:
            notes["Symmetry"] = "Enforced by half-laminate formulation."
            penalty_map.setdefault("Symmetry", [])

        if (
            (objective_rule_names and "InterlaminarShearTotal" in objective_rule_names)
            or (penalty_equalities and "InterlaminarShearTotal" in penalty_equalities)
            or (penalty_upper_bounds and "InterlaminarShearTotal" in penalty_upper_bounds)
        ):
            weight = 1
            for rule in rules_to_apply:
                if isinstance(rule, InterlaminarShearRule):
                    weight = rule.config.weight
                    break
            penalty_map["InterlaminarShearTotal"] = (
                self._build_interlaminar_total_penalties(model, vars, data, weight)
            )

        if penalty_equalities:
            for name, target in penalty_equalities.items():
                penalties = penalty_map.get(name)
                if penalties is None:
                    continue
                count_expr = sum(var for var, _ in penalties)
                model.Add(count_expr == int(target))
        if penalty_upper_bounds:
            for name, bound in penalty_upper_bounds.items():
                penalties = penalty_map.get(name)
                if penalties is None:
                    continue
                count_expr = sum(var for var, _ in penalties)
                model.Add(count_expr <= int(bound))

        objective_terms = []
        if objective_rule_names is not None and stage_name != "feasible":
            use_count = objective_use_count or set()
            for name in objective_rule_names:
                for var, weight in penalty_map.get(name, []):
                    obj_weight = 1 if name in use_count else weight
                    objective_terms.append((var, obj_weight))
        else:
            lexicographic = lexicographic_tiers or self.lexicographic_tiers
            if lexicographic and stage_name != "feasible":
                tiers = []
                for tier_rules in lexicographic:
                    tier_terms = []
                    for name in tier_rules:
                        tier_terms.extend(penalty_map.get(name, []))
                    tiers.append(tier_terms)
                scaled = scale_lexicographic_tiers(tiers)
                for tier in scaled:
                    objective_terms.extend(tier)
            else:
                for items in penalty_map.values():
                    objective_terms.extend(items)

        if objective_terms and stage_name != "feasible":
            model.Minimize(sum(weight * var for var, weight in objective_terms))

        solver = cp_model.CpSolver()
        solver.parameters.num_search_workers = self.num_search_workers
        solver.parameters.random_seed = self.random_seed
        stage_limit = time_limit_s if time_limit_s is not None else self.time_limit_s
        if stage_limit is not None:
            solver.parameters.max_time_in_seconds = stage_limit
        if use_lns and stage_name == "polish":
            solver.parameters.use_lns = True
        if hints:
            solver.parameters.search_branching = solver.parameters.HINT_SEARCH

        stats = {}
        if collect_stats:
            stats = self._collect_model_stats(model)

        status = solver.Solve(model)
        status_name = solver.StatusName(status)
        infeasible_assumptions = []
        if status == cp_model.INFEASIBLE and assumption_labels and explain_infeasibility:
            for idx in solver.SufficientAssumptionsForInfeasibility():
                label = assumption_labels.get(idx, f"assumption_{idx}")
                infeasible_assumptions.append(label)

        if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            grid = self._extract_grid(solver, vars, data)
            objective_value = (
                int(solver.ObjectiveValue())
                if objective_terms and stage_name != "feasible"
                else 0
            )
        else:
            grid = []
            objective_value = None

        rule_report = {}
        for rule in rules_to_apply:
            if not rule.config.enabled:
                continue
            penalties = penalty_map.get(rule.name, [])
            penalty_sum = 0
            count_sum = 0
            if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
                for var, weight in penalties:
                    val = int(solver.Value(var))
                    penalty_sum += val * weight
                    count_sum += val
            rule_report[rule.name] = {"penalty": penalty_sum, "count": count_sum}

        if "InterlaminarShearTotal" in penalty_map and "InterlaminarShearTotal" not in rule_report:
            penalties = penalty_map.get("InterlaminarShearTotal", [])
            penalty_sum = 0
            count_sum = 0
            if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
                for var, weight in penalties:
                    val = int(solver.Value(var))
                    penalty_sum += val * weight
                    count_sum += val
            rule_report["InterlaminarShearTotal"] = {
                "penalty": penalty_sum,
                "count": count_sum,
            }

        if symmetry_elided and "Symmetry" not in rule_report:
            rule_report["Symmetry"] = {"penalty": 0, "count": 0}

        return SSTSolution(
            status=status_name,
            objective_value=objective_value,
            grid=grid,
            rule_report=rule_report,
            notes=notes,
            infeasible_assumptions=infeasible_assumptions,
            stats=stats,
        )

    def _build_variables(self, model: cp_model.CpModel, data):
        R = data["R"]
        row_weights = data["row_weights"]
        angle = [model.NewIntVar(0, 3, f"angle_{r}") for r in range(R)]
        active = [
            [model.NewBoolVar(f"active_{r}_{p}") for p in range(self.P)]
            for r in range(R)
        ]

        angle_is = []
        for r in range(R):
            row = []
            for a in range(4):
                row.append(_bool_eq(model, angle[r], a, f"angle_is_{r}_{a}"))
            angle_is.append(row)

        cell_is = []
        for r in range(R):
            row = []
            for p in range(self.P):
                row.append(
                    [
                        _bool_and(
                            model,
                            [active[r][p], angle_is[r][a]],
                            f"cell_{r}_{p}_{a}",
                        )
                        for a in range(4)
                    ]
                )
            cell_is.append(row)

        count_theta = []
        for p in range(self.P):
            counts = []
            for a in range(4):
                count = model.NewIntVar(0, self.T[p], f"count_{p}_{a}")
                model.Add(
                    count
                    == sum(
                        row_weights[r] * cell_is[r][p][a] for r in range(R)
                    )
                )
                counts.append(count)
            count_theta.append(counts)

        drop = []
        for r in range(R):
            row = []
            for p in range(self.P):
                d = model.NewBoolVar(f"drop_{r}_{p}")
                model.Add(d + active[r][p] == 1)
                row.append(d)
            drop.append(row)

        return {
            "angle": angle,
            "active": active,
            "angle_is": angle_is,
            "cell_is": cell_is,
            "count_theta": count_theta,
            "drop": drop,
        }

    def _needs_adjacency(self, rules: Sequence[Rule]) -> bool:
        for rule in rules:
            if not rule.config.enabled:
                continue
            if isinstance(rule, MaxGroupingRule) and rule.config.params.get(
                "assumption_friendly", False
            ):
                return True
            if isinstance(rule, (CouplingRule, InterlaminarShearRule)):
                return True
        return False

    def _build_adjacency(self, model: cp_model.CpModel, vars, data):
        active = vars["active"]
        R_full = data["R_full"]
        P = data["P"]
        row_map = data["row_map_full_to_model"]

        def active_at(r_full, p):
            return active[row_map[r_full]][p]

        next_is_k = [
            [[None for _ in range(P)] for _ in range(R_full)] for _ in range(R_full)
        ]
        has_below = [[None for _ in range(P)] for _ in range(R_full)]
        for p in range(P):
            for r in range(R_full):
                candidates = []
                for k in range(r + 1, R_full):
                    adj = model.NewBoolVar(f"next_{r}_{k}_{p}")
                    model.AddImplication(adj, active_at(r, p))
                    model.AddImplication(adj, active_at(k, p))
                    for t in range(r + 1, k):
                        model.AddImplication(adj, active_at(t, p).Not())
                    next_is_k[r][k][p] = adj
                    candidates.append(adj)
                if candidates:
                    hb = _bool_or(
                        model,
                        [active_at(k, p) for k in range(r + 1, R_full)],
                        f"has_below_{r}_{p}",
                    )
                    has_below[r][p] = hb
                    model.Add(sum(candidates) <= active_at(r, p))
                    both = _bool_and(
                        model, [active_at(r, p), hb], f"has_next_{r}_{p}"
                    )
                    model.Add(sum(candidates) == both)
                else:
                    hb = model.NewBoolVar(f"has_below_{r}_{p}")
                    model.Add(hb == 0)
                    has_below[r][p] = hb
        return {"next_is_k": next_is_k, "has_below": has_below}

    def _add_core_constraints(
        self, model: cp_model.CpModel, vars, data, assumption_fn=None
    ) -> None:
        angle = vars["angle"]
        active = vars["active"]
        count_theta = vars["count_theta"]
        targets = data["targets"]
        R = data["R"]
        row_weights = data["row_weights"]
        row_map = data["row_map_full_to_model"]
        for p in range(self.P):
            model.Add(sum(row_weights[r] * active[r][p] for r in range(R)) == self.T[p])
        for r in range(R):
            for p in range(self.P - 1):
                model.Add(active[r][p] >= active[r][p + 1])
        for (r, p), value in self.locks.items():
            if r < 0 or r >= data["R_full"] or p < 0 or p >= self.P:
                raise ValueError("Lock index out of bounds")
            r_model = row_map[r]
            idx = _normalize_angle_value(value)
            assumption = None
            if idx is None:
                label = f"lock[{r},{p}]=DROP"
            else:
                label = f"lock[{r},{p}]={_angle_to_str(idx)}"
            if assumption_fn is not None:
                assumption = assumption_fn(label)
            if idx is None:
                _enforce_if(model.Add(active[r_model][p] == 0), assumption)
            else:
                _enforce_if(model.Add(active[r_model][p] == 1), assumption)
                _enforce_if(model.Add(angle[r_model] == idx), assumption)
        for p in range(self.P):
            for a in range(4):
                target = targets[p][a]
                if target > 0:
                    assumption = None
                    if assumption_fn is not None:
                        label = f"target[{p},{_angle_to_str(a)}]={target}"
                        assumption = assumption_fn(label)
                    _enforce_if(model.Add(count_theta[p][a] == target), assumption)

    def _apply_hints(self, model: cp_model.CpModel, vars, hints: Dict, data) -> None:
        if not hints:
            return
        angle = vars["angle"]
        active = vars["active"]
        R_full = data["R_full"]
        R_model = data["R"]
        row_map = data["row_map_full_to_model"]

        def map_row(idx, length):
            if length == R_model:
                return idx
            if length == R_full:
                return row_map[idx]
            return None

        if "angle" in hints:
            angle_hints = {}
            length = len(hints["angle"])
            for r, value in enumerate(hints["angle"]):
                mapped = map_row(r, length)
                if mapped is None:
                    continue
                idx = _normalize_angle_value(value)
                if idx is None:
                    continue
                if mapped in angle_hints and angle_hints[mapped] != idx:
                    angle_hints[mapped] = None
                else:
                    angle_hints[mapped] = idx
            for r, idx in angle_hints.items():
                if idx is not None:
                    model.AddHint(angle[r], idx)
        if "active" in hints:
            active_hints = {}
            length = len(hints["active"])
            for r, row in enumerate(hints["active"]):
                mapped = map_row(r, length)
                if mapped is None:
                    continue
                for p, val in enumerate(row):
                    key = (mapped, p)
                    if key in active_hints and active_hints[key] != int(val):
                        active_hints[key] = None
                    else:
                        active_hints[key] = int(val)
            for (r, p), val in active_hints.items():
                if val is not None:
                    model.AddHint(active[r][p], val)
        if "grid" in hints:
            angle_hint = {}
            active_hint = {}
            length = len(hints["grid"])
            for r, row in enumerate(hints["grid"]):
                mapped = map_row(r, length)
                if mapped is None:
                    continue
                for p, val in enumerate(row):
                    idx = _normalize_angle_value(val)
                    if idx is None:
                        key = (mapped, p)
                        if key in active_hint and active_hint[key] != 0:
                            active_hint[key] = None
                        else:
                            active_hint[key] = 0
                    else:
                        key = (mapped, p)
                        if key in active_hint and active_hint[key] != 1:
                            active_hint[key] = None
                        else:
                            active_hint[key] = 1
                        angle_hint.setdefault(mapped, set()).add(idx)
            for (r, p), val in active_hint.items():
                if val is not None:
                    model.AddHint(active[r][p], val)
            for r, indices in angle_hint.items():
                if len(indices) == 1:
                    model.AddHint(angle[r], next(iter(indices)))

    def _apply_fixed_grid(
        self, model: cp_model.CpModel, vars, data, grid: List[List[str]]
    ) -> None:
        angle = vars["angle"]
        active = vars["active"]
        R_full = data["R_full"]
        P = data["P"]
        row_map = data["row_map_full_to_model"]
        if len(grid) != R_full:
            raise ValueError("Fixed grid row count does not match R_full.")
        for row in grid:
            if len(row) != P:
                raise ValueError("Fixed grid column count does not match panel count.")
        fixed_angles = {}
        for r_full in range(R_full):
            r_model = row_map[r_full]
            for p in range(P):
                idx = _normalize_angle_value(grid[r_full][p])
                if idx is None:
                    model.Add(active[r_model][p] == 0)
                else:
                    model.Add(active[r_model][p] == 1)
                    if r_model in fixed_angles and fixed_angles[r_model] != idx:
                        raise ValueError("Fixed grid has inconsistent row angles.")
                    fixed_angles[r_model] = idx
        for r_model, idx in fixed_angles.items():
            model.Add(angle[r_model] == idx)

    def _extract_grid(self, solver: cp_model.CpSolver, vars, data) -> List[List[str]]:
        angle = vars["angle"]
        active = vars["active"]
        R_full = data["R_full"]
        row_map = data["row_map_full_to_model"]
        grid = []
        for r in range(R_full):
            r_model = row_map[r]
            row = []
            angle_str = _angle_to_str(int(solver.Value(angle[r_model])))
            for p in range(self.P):
                if solver.Value(active[r_model][p]) == 0:
                    row.append("DROP")
                else:
                    row.append(angle_str)
            grid.append(row)
        return grid


def _normalize_targets_for_validation(
    targets: Optional[Sequence[object]], panel_count: int
) -> List[List[int]]:
    if targets is None:
        return [[0, 0, 0, 0] for _ in range(panel_count)]
    if len(targets) != panel_count:
        raise ValueError("targets length must match panel count")
    normalized = []
    for entry in targets:
        if isinstance(entry, dict):
            counts = [0, 0, 0, 0]
            for key, val in entry.items():
                idx = _normalize_angle_value(key)
                if idx is None:
                    raise ValueError("DROP not allowed in targets")
                counts[idx] = int(val)
            normalized.append(counts)
        else:
            if len(entry) != 4:
                raise ValueError("targets entries must have 4 values")
            normalized.append([int(v) for v in entry])
    return normalized


def validate_solution(
    T: Sequence[int],
    grid: List[List[str]],
    locks: Optional[Dict[Tuple[int, int], object]] = None,
    targets: Optional[Sequence[object]] = None,
    expected_rule_counts: Optional[Dict[str, int]] = None,
) -> List[str]:
    errors = []
    locks = locks or {}
    P = len(T)
    R = max(T) if T else 0

    if len(grid) != R:
        errors.append(f"Grid row count {len(grid)} does not match R={R}.")
        return errors
    for row in grid:
        if len(row) != P:
            errors.append("Grid column count does not match panel count.")
            return errors

    allowed = set(ANGLE_STRINGS + ["DROP"])
    for r in range(R):
        for p in range(P):
            val = grid[r][p]
            if val not in allowed:
                errors.append(f"Illegal value at ({r},{p}): {val}.")

    for p in range(P):
        count = sum(1 for r in range(R) if grid[r][p] != "DROP")
        if count != T[p]:
            errors.append(f"Ply count mismatch in panel {p}: {count} != {T[p]}.")

    for r in range(R):
        for p in range(P - 1):
            left_active = grid[r][p] != "DROP"
            right_active = grid[r][p + 1] != "DROP"
            if left_active < right_active:
                errors.append(f"Monotonicity violated at ({r},{p}).")

    norm_targets = _normalize_targets_for_validation(targets, P)
    for p in range(P):
        counts = {angle: 0 for angle in ANGLE_STRINGS}
        for r in range(R):
            val = grid[r][p]
            if val != "DROP":
                counts[val] += 1
        for a, angle in enumerate(ANGLE_STRINGS):
            target = norm_targets[p][a]
            if target > 0 and counts[angle] != target:
                errors.append(
                    f"Target mismatch panel {p} angle {angle}: {counts[angle]} != {target}."
                )

    for (r, p), value in locks.items():
        if r < 0 or r >= R or p < 0 or p >= P:
            errors.append(f"Lock index out of bounds ({r},{p}).")
            continue
        idx = _normalize_angle_value(value)
        expected = "DROP" if idx is None else _angle_to_str(idx)
        if grid[r][p] != expected:
            errors.append(
                f"Lock mismatch at ({r},{p}): {grid[r][p]} != {expected}."
            )

    shear_bad = 0
    coupling_bad = 0
    for p in range(P):
        active_rows = [r for r in range(R) if grid[r][p] != "DROP"]
        for i in range(len(active_rows) - 1):
            r = active_rows[i]
            k = active_rows[i + 1]
            angle_r = grid[r][p]
            angle_k = grid[k][p]
            if {angle_r, angle_k} == {"0", "90"}:
                shear_bad += 1
            if {angle_r, angle_k} != {"+45", "-45"}:
                coupling_bad += 1

    if expected_rule_counts:
        expected_shear = expected_rule_counts.get("InterlaminarShear")
        if expected_shear is not None and expected_shear != shear_bad:
            errors.append(
                f"InterlaminarShear count mismatch: {shear_bad} != {expected_shear}."
            )
        expected_coupling = expected_rule_counts.get("Coupling")
        if expected_coupling is not None and expected_coupling != coupling_bad:
            errors.append(
                f"Coupling count mismatch: {coupling_bad} != {expected_coupling}."
            )

    return errors


def _build_benchmark_rules(
    symmetry_mode: str,
    adjacency_on: bool,
    regular_on: bool,
    max_group: int,
) -> List[Rule]:
    rules: List[Rule] = [
        SymmetryRule(RuleConfig(enabled=True, mode=symmetry_mode, weight=3)),
        BalanceRule(RuleConfig(enabled=True, mode="SOFT", weight=2)),
        MaxGroupingRule(
            RuleConfig(enabled=True, mode="HARD", params={"max_group": max_group})
        ),
    ]
    if adjacency_on:
        rules.append(CouplingRule(RuleConfig(enabled=True, mode="SOFT", weight=2)))
        rules.append(
            InterlaminarShearRule(RuleConfig(enabled=True, mode="SOFT", weight=2))
        )
    if regular_on:
        rules.append(RegularDistributionRule(RuleConfig(enabled=True, mode="SOFT", weight=1)))
    return rules


def run_benchmarks(short: bool = False, verbose: bool = True) -> List[Dict]:
    import time

    cases = [
        {
            "name": "A",
            "T": [72, 64, 56, 48, 40],
            "locks": {(0, 0): "+45", (1, 0): "-45", (0, 4): "+45", (1, 4): "-45"},
            "targets": [
                {"+45": 18, "-45": 18},
                {},
                {},
                {},
                {},
            ],
        },
        {
            "name": "B",
            "T": [120, 110, 100, 90, 80],
            "locks": {},
            "targets": None,
        },
    ]
    configs = []
    for adjacency_on in (False, True):
        for regular_on in (False, True):
            for symmetry_mode in ("HARD", "SOFT"):
                for max_group in (3, 4):
                    configs.append(
                        {
                            "adjacency_on": adjacency_on,
                            "regular_on": regular_on,
                            "symmetry_mode": symmetry_mode,
                            "max_group": max_group,
                        }
                    )
    if short:
        cases = cases[:1]
        configs = configs[:2]

    results = []
    for case in cases:
        case_configs = configs
        if case["name"] == "B":
            case_configs = [cfg for cfg in configs if not cfg["adjacency_on"]]
        for cfg in case_configs:
            rules = _build_benchmark_rules(
                cfg["symmetry_mode"],
                cfg["adjacency_on"],
                cfg["regular_on"],
                cfg["max_group"],
            )
            problem = SSTProblem(
                T=case["T"],
                locks=case["locks"],
                targets=case["targets"],
                rules=rules,
                time_limit_s=0.05 if short else 0.1,
            )
            start = time.perf_counter()
            sol = problem.solve(stage="polish", collect_stats=True, explain_infeasibility=False)
            runtime = time.perf_counter() - start
            result = {
                "case": case["name"],
                "config": cfg,
                "runtime_s": runtime,
                "status": sol.status,
                "objective": sol.objective_value,
                "penalties": sol.rule_report,
                "vars": sol.stats,
            }
            results.append(result)
            if verbose:
                print(
                    f"Benchmark {case['name']} cfg={cfg} runtime={runtime:.3f}s "
                    f"status={sol.status} obj={sol.objective_value} "
                    f"vars={sol.stats}"
                )
                for name, report in sol.rule_report.items():
                    print(
                        f"  {name}: penalty={report['penalty']} count={report['count']}"
                    )
    return results


def run_scenario_a_pareto(
    deltas: Sequence[int] = (0, 2, 6, 10),
    band_k: int = 10,
) -> List[Dict[str, object]]:
    from sst_scoring import score_sst

    T = [40, 36, 34, 28, 24, 22]
    targets = [
        {"0": 16, "+45": 8, "-45": 8, "90": 8},
        {"0": 12, "+45": 8, "-45": 8, "90": 8},
        {"0": 10, "+45": 8, "-45": 8, "90": 8},
        {"0": 8, "+45": 6, "-45": 6, "90": 8},
        {"0": 6, "+45": 6, "-45": 6, "90": 6},
        {"0": 6, "+45": 6, "-45": 6, "90": 4},
    ]
    rules = [
        SymmetryRule(RuleConfig(enabled=True, mode="HARD")),
        BalanceRule(RuleConfig(enabled=True, mode="HARD")),
        OrientationPercentageRule(
            RuleConfig(
                enabled=True,
                mode="HARD",
                params={
                    "min_pct": 0.08,
                    "max_pct": 0.67,
                    "special_max_pct": {"0": 0.80, "90": 0.80},
                },
            )
        ),
        MaxGroupingRule(RuleConfig(enabled=True, mode="HARD", params={"max_group": 3})),
        InterlaminarShearRule(RuleConfig(enabled=True, mode="SOFT", weight=800)),
        ExternalPliesRule(RuleConfig(enabled=True, mode="SOFT", weight=200)),
        DropOffUniformRule(RuleConfig(enabled=True, mode="SOFT", weight=120)),
        CouplingRule(RuleConfig(enabled=True, mode="SOFT", weight=60)),
        RegularDistributionRule(RuleConfig(enabled=True, mode="SOFT", weight=8)),
    ]
    time_limits = {"feasible": 0.2, "optimize_core": 1.0, "polish": 10.0}
    problem = SSTProblem(T=T, targets=targets, rules=rules, num_search_workers=1, random_seed=1)

    def solve_with_retry(
        *,
        require_optimal: bool,
        **kwargs,
    ) -> SSTSolution:
        sol = problem.solve(**kwargs)
        if sol.status in ("OPTIMAL", "FEASIBLE"):
            if not require_optimal or sol.status == "OPTIMAL":
                return sol
        retry_limit = max(float(time_limits["polish"]), 2.0)
        if retry_limit <= float(time_limits["polish"]) + 1e-9:
            return sol
        return problem.solve(**{**kwargs, "time_limit_s": retry_limit})

    sol_band, ib_star, sol_total, it_star = problem._compute_interlaminar_optima(
        solve_with_retry=solve_with_retry,
        explain_infeasibility=False,
        time_limit_s=time_limits["polish"],
        adjacency_band_k=band_k,
    )
    if sol_band is None or ib_star is None:
        print("Failed to compute Ib*; aborting Pareto sweep.")
        return []
    if sol_total is None or it_star is None:
        print("Failed to compute It*; aborting Pareto sweep.")
        return []
    if sol_band.grid:
        metrics_ib = score_sst(
            sol_band.grid,
            T=T,
            band_k=band_k,
            drop_window=3,
            drop_k=1,
            min_pct=0.08,
            max_pct=0.67,
            special_max_pct={"0": 0.80, "90": 0.80},
            reg_weight=8,
        )
        ib_star_report = metrics_ib.inband_0_90
    else:
        ib_star_report = ib_star
    if sol_total.grid:
        metrics_it = score_sst(
            sol_total.grid,
            T=T,
            band_k=band_k,
            drop_window=3,
            drop_k=1,
            min_pct=0.08,
            max_pct=0.67,
            special_max_pct={"0": 0.80, "90": 0.80},
            reg_weight=8,
        )
        it_star_report = metrics_it.total_0_90
    else:
        it_star_report = it_star

    soft_names = []
    for rule in problem._rules_for_stage("polish", rules):
        if not rule.config.enabled:
            continue
        if rule.config.mode.upper() != "SOFT":
            continue
        if not rule.supports_soft:
            continue
        soft_names.append(rule.name)
    results = []
    print(
        "delta  status                inband_0_90  total_0_90  external_viol  drop_pack  coupling_bad  reg_penalty  objective"
    )
    print(f"Ib*={ib_star_report} It*={it_star_report}")
    for delta in deltas:
        total_bound = it_star + max(0, int(delta))
        delta_hint = None
        sol = problem._solve_polish_epsilon_delta(
            solve_with_retry=solve_with_retry,
            hints=delta_hint,
            explain_infeasibility=False,
            time_limit_s=time_limits["polish"],
            adjacency_band_k=band_k,
            collect_stats=False,
            use_lns=False,
            soft_names=soft_names,
            ib_star=ib_star,
            total_bound=total_bound,
        )
        fallback_grid = sol_total.grid if sol_total and sol_total.grid else sol_band.grid
        grid_for_score = sol.grid if sol and sol.grid else fallback_grid
        if sol and sol.grid:
            metrics = score_sst(
                grid_for_score,
                T=T,
                band_k=band_k,
                drop_window=3,
                drop_k=1,
                min_pct=0.08,
                max_pct=0.67,
                special_max_pct={"0": 0.80, "90": 0.80},
                reg_weight=8,
            )
        else:
            metrics = score_sst(
                grid_for_score if grid_for_score else [["DROP" for _ in range(len(T))]],
                T=T,
                band_k=band_k,
                drop_window=3,
                drop_k=1,
                min_pct=0.08,
                max_pct=0.67,
                special_max_pct={"0": 0.80, "90": 0.80},
                reg_weight=8,
            )
        status_label = sol.status if sol else "UNKNOWN"
        if status_label == "UNKNOWN" and grid_for_score:
            status_label = "UNKNOWN (fallback)"
        hit_bound = "Y" if metrics.total_0_90 == (it_star_report + int(delta)) else "N"
        reg_penalty = metrics.reg_penalty
        objective = sol.objective_value if sol else None
        print(
            f"{delta:<5d} {status_label:<20} {metrics.inband_0_90:<12d} {metrics.total_0_90:<11d} "
            f"{metrics.external_violations:<14d} {metrics.drop_event_excess:<9d} "
            f"{metrics.coupling_bad:<13d} {reg_penalty:<12d} {objective}"
        )
        print(
            f"      achieved_total={metrics.total_0_90} "
            f"bound={it_star_report + int(delta)} hit_bound={hit_bound}"
        )
        results.append(
            {
                "delta": delta,
                "status": status_label,
                "inband_0_90": metrics.inband_0_90,
                "total_0_90": metrics.total_0_90,
                "external_viol": metrics.external_violations,
                "drop_pack": metrics.drop_event_excess,
                "coupling_bad": metrics.coupling_bad,
                "reg_penalty": reg_penalty,
                "objective": objective,
                "total_bound": it_star_report + int(delta),
                "hit_bound": hit_bound,
            }
        )
    return results


def run_scenario_a_interlaminar_check(
    band_k: int = 10,
    time_limit_s: float = 10.0,
) -> None:
    from sst_scoring import score_sst

    T = [40, 36, 34, 28, 24, 22]
    targets = [
        {"0": 16, "+45": 8, "-45": 8, "90": 8},
        {"0": 12, "+45": 8, "-45": 8, "90": 8},
        {"0": 10, "+45": 8, "-45": 8, "90": 8},
        {"0": 8, "+45": 6, "-45": 6, "90": 8},
        {"0": 6, "+45": 6, "-45": 6, "90": 6},
        {"0": 6, "+45": 6, "-45": 6, "90": 4},
    ]
    rules = [
        SymmetryRule(RuleConfig(enabled=True, mode="HARD")),
        BalanceRule(RuleConfig(enabled=True, mode="HARD")),
        OrientationPercentageRule(
            RuleConfig(
                enabled=True,
                mode="HARD",
                params={
                    "min_pct": 0.08,
                    "max_pct": 0.67,
                    "special_max_pct": {"0": 0.80, "90": 0.80},
                },
            )
        ),
        MaxGroupingRule(RuleConfig(enabled=True, mode="HARD", params={"max_group": 3})),
        InterlaminarShearRule(RuleConfig(enabled=True, mode="SOFT", weight=800)),
        ExternalPliesRule(RuleConfig(enabled=True, mode="SOFT", weight=200)),
        DropOffUniformRule(RuleConfig(enabled=True, mode="SOFT", weight=120)),
        CouplingRule(RuleConfig(enabled=True, mode="SOFT", weight=60)),
        RegularDistributionRule(RuleConfig(enabled=True, mode="SOFT", weight=8)),
    ]
    problem = SSTProblem(T=T, targets=targets, rules=rules, num_search_workers=1, random_seed=1)

    def solve_with_retry(
        *,
        require_optimal: bool,
        **kwargs,
    ) -> SSTSolution:
        sol = problem.solve(**kwargs)
        if sol.status in ("OPTIMAL", "FEASIBLE"):
            if not require_optimal or sol.status == "OPTIMAL":
                return sol
        retry_limit = max(float(time_limit_s), 2.0)
        if retry_limit <= float(time_limit_s) + 1e-9:
            return sol
        return problem.solve(**{**kwargs, "time_limit_s": retry_limit})

    sol_band, ib_star, sol_total, it_star = problem._compute_interlaminar_optima(
        solve_with_retry=solve_with_retry,
        explain_infeasibility=False,
        time_limit_s=time_limit_s,
        adjacency_band_k=band_k,
    )
    print("Scenario A interlaminar check")
    if sol_band is None:
        print("Step1 failed (no solution).")
        return
    metrics_band = score_sst(
        sol_band.grid,
        T=T,
        band_k=band_k,
        drop_window=3,
        drop_k=1,
        min_pct=0.08,
        max_pct=0.67,
        special_max_pct={"0": 0.80, "90": 0.80},
        reg_weight=8,
    )
    _print_interlaminar_audit(
        "Step1",
        sol_band.status,
        ib_star,
        metrics_band,
        len(T),
    )
    if sol_total is None:
        print("Step2 failed (no solution).")
        return
    metrics_total = score_sst(
        sol_total.grid,
        T=T,
        band_k=band_k,
        drop_window=3,
        drop_k=1,
        min_pct=0.08,
        max_pct=0.67,
        special_max_pct={"0": 0.80, "90": 0.80},
        reg_weight=8,
    )
    _print_interlaminar_audit(
        "Step2",
        sol_total.status,
        it_star,
        metrics_total,
        len(T),
    )


def _print_interlaminar_audit(
    label: str,
    status: str,
    solver_value: Optional[int],
    metrics,
    panel_count: int,
) -> None:
    total_pairs = [
        pair
        for pair in metrics.adjacency_pairs_total
        if {pair[3], pair[4]} == {"0", "90"}
    ]
    inband_pairs = [
        pair
        for pair in metrics.adjacency_pairs_inband
        if {pair[3], pair[4]} == {"0", "90"}
    ]
    total_counts = {p: 0 for p in range(panel_count)}
    inband_counts = {p: 0 for p in range(panel_count)}
    for p, _, _, _, _, _ in total_pairs:
        total_counts[p] += 1
    for p, _, _, _, _, _ in inband_pairs:
        inband_counts[p] += 1
    print(
        f"{label} status={status} solver={solver_value} "
        f"score_inband={metrics.inband_0_90} score_total={metrics.total_0_90}"
    )
    print(f"{label} total 0-90 pairs:")
    for p, r, k, a, b, in_band in total_pairs:
        print(f"  p{p} r{r}-{k} {a}-{b} in_band={in_band}")
    print(f"{label} in-band 0-90 pairs:")
    for p, r, k, a, b, in_band in inband_pairs:
        print(f"  p{p} r{r}-{k} {a}-{b} in_band={in_band}")
    print(f"{label} total counts per panel: {total_counts}")
    print(f"{label} in-band counts per panel: {inband_counts}")


if __name__ == "__main__":
    import argparse
    import sys
    import time
    import unittest

    class TestSST(unittest.TestCase):
        def test_conflicting_locks_infeasible(self):
            problem = SSTProblem(T=[1], locks={(0, 0): "DROP"})
            sol = problem.solve()
            self.assertEqual(sol.status, "INFEASIBLE")

        def test_targets_and_monotonicity(self):
            targets = [
                {"0": 1, "90": 1, "+45": 1},
                {"0": 1, "90": 1},
            ]
            problem = SSTProblem(T=[3, 2], targets=targets)
            sol = problem.solve()
            self.assertIn(sol.status, ("OPTIMAL", "FEASIBLE"))
            grid = sol.grid
            self.assertEqual(len(grid), 3)
            self.assertEqual(validate_solution([3, 2], grid, targets=targets), [])

            def counts_for_panel(panel):
                counts = {"0": 0, "90": 0, "+45": 0, "-45": 0}
                for r in range(len(grid)):
                    val = grid[r][panel]
                    if val != "DROP":
                        counts[val] += 1
                return counts

            counts0 = counts_for_panel(0)
            counts1 = counts_for_panel(1)
            self.assertEqual(counts0["0"], 1)
            self.assertEqual(counts0["90"], 1)
            self.assertEqual(counts0["+45"], 1)
            self.assertEqual(counts1["0"], 1)
            self.assertEqual(counts1["90"], 1)
            for r in range(len(grid)):
                if grid[r][1] != "DROP":
                    self.assertNotEqual(grid[r][0], "DROP")

        def test_interlaminar_penalty(self):
            rule = InterlaminarShearRule(RuleConfig(mode="SOFT", weight=5))
            bad = SSTProblem(
                T=[2],
                locks={(0, 0): "0", (1, 0): "90"},
                rules=[rule],
            ).solve()
            good = SSTProblem(
                T=[2],
                locks={(0, 0): "0", (1, 0): "+45"},
                rules=[rule],
            ).solve()
            self.assertEqual(validate_solution([2], bad.grid, locks={(0, 0): "0", (1, 0): "90"}), [])
            self.assertEqual(validate_solution([2], good.grid, locks={(0, 0): "0", (1, 0): "+45"}), [])
            self.assertGreater(bad.rule_report["InterlaminarShear"]["penalty"], 0)
            self.assertEqual(good.rule_report["InterlaminarShear"]["penalty"], 0)

        def test_interlaminar_across_drop_gap(self):
            rule = InterlaminarShearRule(RuleConfig(mode="SOFT", weight=2))
            locks = {
                (0, 1): "0",
                (1, 1): "DROP",
                (2, 1): "DROP",
                (3, 1): "90",
            }
            problem = SSTProblem(T=[4, 2], locks=locks, rules=[rule])
            sol = problem.solve()
            self.assertIn(sol.status, ("OPTIMAL", "FEASIBLE"))
            errors = validate_solution(
                [4, 2],
                sol.grid,
                locks=locks,
                expected_rule_counts={
                    "InterlaminarShear": sol.rule_report["InterlaminarShear"]["count"]
                },
            )
            self.assertEqual(errors, [])
            self.assertGreater(sol.rule_report["InterlaminarShear"]["count"], 0)

        def test_coupling_across_drop_gap(self):
            rule = CouplingRule(RuleConfig(mode="SOFT", weight=2))
            locks = {
                (0, 1): "+45",
                (1, 1): "DROP",
                (2, 1): "DROP",
                (3, 1): "+45",
            }
            problem = SSTProblem(T=[4, 2], locks=locks, rules=[rule])
            sol = problem.solve()
            self.assertIn(sol.status, ("OPTIMAL", "FEASIBLE"))
            errors = validate_solution(
                [4, 2],
                sol.grid,
                locks=locks,
                expected_rule_counts={
                    "Coupling": sol.rule_report["Coupling"]["count"]
                },
            )
            self.assertEqual(errors, [])
            self.assertGreater(sol.rule_report["Coupling"]["count"], 0)

        def test_grouping_rule_infeasible(self):
            rule = MaxGroupingRule(RuleConfig(mode="HARD", params={"max_group": 2}))
            problem = SSTProblem(
                T=[3],
                locks={(0, 0): "0", (1, 0): "0", (2, 0): "0"},
                rules=[rule],
            )
            sol = problem.solve()
            self.assertEqual(sol.status, "INFEASIBLE")

        def test_half_laminate_symmetry_matches_full(self):
            locks = {(0, 0): "+45", (1, 0): "0", (2, 0): "90"}
            rules = [SymmetryRule(RuleConfig(mode="HARD"))]
            half = SSTProblem(T=[6], locks=locks, rules=rules, use_half_laminate=True)
            full = SSTProblem(T=[6], locks=locks, rules=rules, use_half_laminate=False)
            sol_half = half.solve()
            sol_full = full.solve()
            self.assertIn(sol_half.status, ("OPTIMAL", "FEASIBLE"))
            self.assertIn(sol_full.status, ("OPTIMAL", "FEASIBLE"))
            self.assertEqual(sol_half.grid, sol_full.grid)
            self.assertEqual(validate_solution([6], sol_half.grid, locks=locks), [])
            for r in range(6):
                self.assertEqual(sol_half.grid[r][0], sol_half.grid[5 - r][0])

        def test_half_laminate_soft_penalties_equivalent(self):
            locks = {
                (0, 0): "+45",
                (1, 0): "0",
                (2, 0): "0",
                (3, 0): "+45",
                (0, 1): "+45",
                (1, 1): "DROP",
                (2, 1): "DROP",
                (3, 1): "+45",
            }
            rules = [
                SymmetryRule(RuleConfig(mode="HARD")),
                RegularDistributionRule(RuleConfig(mode="SOFT", weight=1)),
                DropOffUniformRule(
                    RuleConfig(mode="SOFT", weight=1, params={"window": 2, "k": 0})
                ),
            ]
            full = SSTProblem(T=[4, 2], locks=locks, rules=rules, use_half_laminate=False)
            half = SSTProblem(T=[4, 2], locks=locks, rules=rules, use_half_laminate=True)
            sol_full = full.solve(stage="polish")
            sol_half = half.solve(stage="polish")
            self.assertIn(sol_full.status, ("OPTIMAL", "FEASIBLE"))
            self.assertIn(sol_half.status, ("OPTIMAL", "FEASIBLE"))
            self.assertEqual(sol_full.grid, sol_half.grid)
            self.assertEqual(sol_full.objective_value, sol_half.objective_value)
            self.assertEqual(
                sol_full.rule_report["RegularDistribution"],
                sol_half.rule_report["RegularDistribution"],
            )
            self.assertEqual(
                sol_full.rule_report["DropOffUniform"],
                sol_half.rule_report["DropOffUniform"],
            )

        def test_staged_solve_improves_objective(self):
            rules = [BalanceRule(RuleConfig(mode="SOFT", weight=3))]
            problem = SSTProblem(T=[4], rules=rules)
            sol = problem.solve_staged()
            self.assertIn(sol.status, ("OPTIMAL", "FEASIBLE"))
            core_obj = sol.notes.get("stage_optimize_core_objective")
            polish_obj = sol.notes.get("stage_polish_objective")
            self.assertIsNotNone(core_obj)
            self.assertIsNotNone(polish_obj)
            self.assertLessEqual(polish_obj, core_obj)

        def test_benchmark_smoke(self):
            start = time.perf_counter()
            results = run_benchmarks(short=True, verbose=False)
            elapsed = time.perf_counter() - start
            self.assertTrue(results)
            self.assertLess(elapsed, 5.0)

        def test_grouping_infeasible_assumptions(self):
            rule = MaxGroupingRule(
                RuleConfig(
                    mode="HARD", params={"max_group": 2, "assumption_friendly": True}
                )
            )
            locks = {(0, 0): "0", (1, 0): "0", (2, 0): "0"}
            problem = SSTProblem(T=[3], locks=locks, rules=[rule])
            sol = problem.solve()
            self.assertEqual(sol.status, "INFEASIBLE")
            self.assertIn("hard_rule:MaxGrouping", sol.infeasible_assumptions)

        def test_dropoff_uniform_events_not_panel_drops(self):
            rule = DropOffUniformRule(
                RuleConfig(mode="SOFT", weight=1, params={"window": 3, "k": 0})
            )
            locks = {
                (0, 0): "0",
                (1, 0): "0",
                (2, 0): "0",
                (0, 1): "0",
                (1, 1): "0",
                (2, 1): "DROP",
                (0, 2): "0",
                (1, 2): "DROP",
                (2, 2): "DROP",
            }
            problem = SSTProblem(T=[3, 2, 1], locks=locks, rules=[rule])
            sol = problem.solve()
            self.assertIn(sol.status, ("OPTIMAL", "FEASIBLE"))
            self.assertEqual(sol.rule_report["DropOffUniform"]["count"], 2)

    class TestAcceptanceScenarios(unittest.TestCase):
        def test_acceptance_s1_locked_and_targets(self):
            locks = {(0, 0): "+45", (1, 0): "-45"}
            targets = [{"+45": 8, "-45": 8, "0": 0, "90": 0}]
            problem = SSTProblem(T=[16], locks=locks, targets=targets)
            sol = problem.solve()
            self.assertIn(sol.status, ("OPTIMAL", "FEASIBLE"))
            self.assertEqual(validate_solution([16], sol.grid, locks=locks, targets=targets), [])
            self.assertEqual(sol.grid[0][0], "+45")
            self.assertEqual(sol.grid[1][0], "-45")
            counts = {angle: 0 for angle in ANGLE_STRINGS}
            for r in range(len(sol.grid)):
                val = sol.grid[r][0]
                if val != "DROP":
                    counts[val] += 1
            self.assertEqual(counts["+45"], 8)
            self.assertEqual(counts["-45"], 8)

        def test_acceptance_s2_targets_only(self):
            targets = [{"0": 6, "90": 2, "+45": 2, "-45": 2}]
            problem = SSTProblem(T=[12], targets=targets)
            sol = problem.solve()
            self.assertIn(sol.status, ("OPTIMAL", "FEASIBLE"))
            self.assertEqual(validate_solution([12], sol.grid, targets=targets), [])
            counts = {angle: 0 for angle in ANGLE_STRINGS}
            for r in range(len(sol.grid)):
                val = sol.grid[r][0]
                if val != "DROP":
                    counts[val] += 1
            self.assertEqual(counts["0"], 6)
            self.assertEqual(counts["90"], 2)
            self.assertEqual(counts["+45"], 2)
            self.assertEqual(counts["-45"], 2)

        def test_acceptance_s3_single_lock(self):
            locks = {(6, 0): "90"}
            targets = [{"0": 0, "90": 0, "+45": 0, "-45": 0}]
            problem = SSTProblem(T=[10], locks=locks, targets=targets)
            sol = problem.solve()
            self.assertIn(sol.status, ("OPTIMAL", "FEASIBLE"))
            self.assertEqual(validate_solution([10], sol.grid, locks=locks, targets=targets), [])
            self.assertEqual(sol.grid[6][0], "90")

        def test_acceptance_s4_no_locks_no_targets(self):
            rule = BalanceRule(RuleConfig(mode="SOFT", weight=3))
            problem = SSTProblem(T=[6], rules=[rule])
            sol = problem.solve()
            self.assertIn(sol.status, ("OPTIMAL", "FEASIBLE"))
            self.assertEqual(validate_solution([6], sol.grid), [])
            self.assertIn("Balance", sol.rule_report)
            self.assertIsInstance(sol.rule_report["Balance"]["penalty"], int)

        def test_acceptance_s5_many_locks_on_thin_panel(self):
            T = [72, 64, 56, 48, 40]
            locks = {}
            for r in range(40):
                locks[(r, 4)] = ANGLE_STRINGS[r % 4]
            problem = SSTProblem(T=T, locks=locks)
            sol = problem.solve()
            self.assertIn(sol.status, ("OPTIMAL", "FEASIBLE"))
            self.assertEqual(validate_solution(T, sol.grid, locks=locks), [])
            for (r, p), value in locks.items():
                self.assertEqual(sol.grid[r][p], value)
            count = sum(1 for r in range(len(sol.grid)) if sol.grid[r][4] != "DROP")
            self.assertEqual(count, 40)

    class TestScoringEvaluator(unittest.TestCase):
        def test_scoring_ok_no_preferred_avoid(self):
            from sst_scoring import score_sst

            ok = [["+45"], ["-45"]]
            m_ok = score_sst(ok, T=[2], band_k=1)
            self.assertEqual(m_ok.total_0_90, 0)
            self.assertEqual(m_ok.coupling_good, 1)
            self.assertEqual(m_ok.coupling_bad, 0)

            not_preferred = [["+45"], ["0"]]
            m_np = score_sst(not_preferred, T=[2], band_k=1)
            self.assertEqual(m_np.total_0_90, 0)
            self.assertEqual(m_np.coupling_good, 0)
            self.assertEqual(m_np.coupling_bad, 1)

            avoid = [["0"], ["90"]]
            m_avoid = score_sst(avoid, T=[2], band_k=1)
            self.assertEqual(m_avoid.total_0_90, 1)

        def test_scoring_interlaminar_sanity(self):
            from sst_scoring import score_sst

            grid = [
                ["0", "0"],
                ["DROP", "90"],
                ["90", "DROP"],
                ["+45", "+45"],
                ["-45", "-45"],
                ["0", "0"],
            ]
            metrics = score_sst(grid, band_k=2)
            self.assertEqual(metrics.total_0_90, 2)
            self.assertEqual(metrics.inband_0_90, 1)
            self.assertNotEqual(metrics.total_0_90, metrics.inband_0_90)
            self.assertEqual(len(metrics.adjacency_pairs_total), 8)
            self.assertEqual(len(metrics.adjacency_pairs_inband), 3)

        def test_scoring_interlaminar_zero(self):
            from sst_scoring import score_sst

            grid = [
                ["0"],
                ["+45"],
                ["90"],
                ["+45"],
                ["0"],
                ["-45"],
            ]
            metrics = score_sst(grid, band_k=2)
            self.assertEqual(metrics.total_0_90, 0)
            self.assertEqual(metrics.inband_0_90, 0)
            self.assertEqual(len(metrics.adjacency_pairs_total), 5)
            self.assertEqual(len(metrics.adjacency_pairs_inband), 2)

        def test_scoring_dropoff_excess(self):
            from sst_scoring import score_sst

            grid = [["0", "0"], ["0", "0"], ["0", "DROP"]]
            metrics = score_sst(grid, T=[3, 2], drop_window=3, drop_k=0)
            self.assertEqual(metrics.drop_event_excess, 1)

        def test_scoring_orientation_violations(self):
            from sst_scoring import orientation_percentage_violations

            grid = [["0"], ["0"], ["0"], ["0"]]
            violations = orientation_percentage_violations(
                grid, [4], min_pct=0.25, max_pct=0.6, special_max_pct={"0": 0.5}
            )
            self.assertTrue(violations)

    parser = argparse.ArgumentParser(description="SST CP-SAT prototype")
    parser.add_argument("--benchmark", action="store_true", help="Run benchmarks")
    parser.add_argument("--short", action="store_true", help="Run short benchmarks")
    parser.add_argument("--pareto", action="store_true", help="Run scenario A delta sweep")
    parser.add_argument(
        "--ib-it-check", action="store_true", help="Run Scenario A interlaminar sanity check"
    )
    args, remaining = parser.parse_known_args()

    if args.benchmark:
        run_benchmarks(short=args.short, verbose=True)
        sys.exit(0)
    if args.pareto:
        run_scenario_a_pareto()
        sys.exit(0)
    if args.ib_it_check:
        run_scenario_a_interlaminar_check()
        sys.exit(0)

    unittest.main(argv=[sys.argv[0]] + remaining)
