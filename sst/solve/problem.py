from __future__ import annotations

import time
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

from ortools.sat.python import cp_model

from sst.model.adjacency import build_adjacency
from sst.model.constraints import add_core_constraints
from sst.model.helpers import _bool_and, _bool_or, _enforce_if, scale_lexicographic_tiers
from sst.model.types import (
    ANGLE_INDEX,
    ANGLE_STRINGS,
    CountsSemantics,
    SSTSolution,
    normalize_counts_semantics,
)
from sst.model.variables import build_variables
from sst.rules.base import Rule, _normalize_angle_value
from sst.rules.coupling import CouplingRule
from sst.rules.dropoff_uniform import DropOffUniformRule
from sst.rules.external_plies import ExternalPliesRule
from sst.rules.general_disorientation import GeneralDisorientationRule
from sst.rules.interlaminar import InterlaminarShearRule
from sst.rules.max_grouping import MaxGroupingRule
from sst.rules.orientation_percentage import OrientationPercentageRule
from sst.rules.regular_distribution import RegularDistributionRule
from sst.rules.same_angle_adjacency import SameAngleAdjacencyRule
from sst.rules.symmetry import SymmetryRule
from sst.solve import staged
from sst.solve.infeasibility import (
    assumption_context,
    collect_infeasible_assumptions,
)
from sst.solve.validation import InputValidator


def _angle_to_str(index: int) -> str:
    return ANGLE_STRINGS[index]


class _CountingCpModel(cp_model.CpModel):
    """CpModel wrapper that counts declared variables without Proto() introspection.

    OR-Tools 9.15+ exposes safer APIs, but calling CpModel.Proto() / IntVar.Proto()
    has been observed to crash on some macOS/arm64 setups. We count variables at
    creation time to keep stats collection safe across versions.
    """

    def __init__(self) -> None:
        super().__init__()
        self._vars_bool = 0
        self._vars_int = 0

    def NewBoolVar(self, name: str):  # noqa: N802 (OR-Tools API uses camelCase)
        self._vars_bool += 1
        return super().new_bool_var(name)

    def NewIntVar(self, lb, ub, name: str):  # noqa: N802
        self._vars_int += 1
        return super().new_int_var(lb, ub, name)

    # Newer OR-Tools exposes snake_case method aliases; keep counters working.
    new_bool_var = NewBoolVar
    new_int_var = NewIntVar

    def stats_dict(self) -> Dict[str, int]:
        total = self._vars_bool + self._vars_int
        return {
            "vars_total": int(total),
            "vars_bool": int(self._vars_bool),
            "vars_int": int(self._vars_int),
        }


class SSTProblem:
    def __init__(
        self,
        T: Sequence[int],
        locks: Optional[Dict[Tuple[int, int], object]] = None,
        targets: Optional[Sequence[object]] = None,
        rules: Optional[List[Rule]] = None,
        counts_semantics: Optional[object] = None,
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
        self.counts_semantics = normalize_counts_semantics(counts_semantics)
        if self.counts_semantics != CountsSemantics.EXACT:
            raise NotImplementedError(
                f"Counts semantics {self.counts_semantics.value} not supported in Basic Mode."
            )
        self.targets = self._normalize_targets(targets)
        self.rules = rules or []
        self.time_limit_s = time_limit_s
        self.num_search_workers = num_search_workers
        self.lexicographic_tiers = lexicographic_tiers
        self.use_half_laminate = use_half_laminate
        self.random_seed = random_seed

    def _normalize_targets(self, targets: Optional[Sequence[object]]) -> List[List[int]]:
        if targets is None:
            raise ValueError("targets are required for exact-count Basic Mode.")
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
        return isinstance(
            rule,
            (
                RegularDistributionRule,
                CouplingRule,
                InterlaminarShearRule,
                GeneralDisorientationRule,
                SameAngleAdjacencyRule,
            ),
        )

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
        stats_fn = getattr(model, "stats_dict", None)
        if callable(stats_fn):
            try:
                return dict(stats_fn())
            except Exception:
                return {}
        return {}

    def solve_staged(
        self,
        stages: Optional[List[str]] = None,
        hints: Optional[Dict] = None,
        use_lns_in_polish: bool = False,
        time_limits: Optional[Dict[str, float]] = None,
        adjacency_band_k: Optional[int] = None,
        collect_stage_stats: bool = False,
        interlaminar_total_delta: int = 6,
        validate_inputs: bool = True,
    ) -> SSTSolution:
        if validate_inputs:
            errors = InputValidator.validate_feasibility(
                T=self.T,
                locks=self.locks,
                targets=self.targets,
                rules=self.rules,
                counts_semantics=self.counts_semantics,
            )
            if errors:
                return SSTSolution(
                    status="INFEASIBLE",
                    objective_value=None,
                    grid=[],
                    rule_report={},
                    notes={"validation_errors": "; ".join(errors)},
                    infeasible_assumptions=errors,
                )
        return staged.solve_staged(
            self,
            stages=stages,
            hints=hints,
            use_lns_in_polish=use_lns_in_polish,
            time_limits=time_limits,
            adjacency_band_k=adjacency_band_k,
            collect_stage_stats=collect_stage_stats,
            interlaminar_total_delta=interlaminar_total_delta,
        )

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
        return staged.solve_polish_lexi_multi(
            self,
            hints=hints,
            explain_infeasibility=explain_infeasibility,
            time_limit_s=time_limit_s,
            adjacency_band_k=adjacency_band_k,
            collect_stats=collect_stats,
            use_lns=use_lns,
            interlaminar_total_delta=interlaminar_total_delta,
        )

    def _compute_interlaminar_optima(
        self,
        *,
        solve_with_retry,
        explain_infeasibility: bool,
        time_limit_s: Optional[float],
        adjacency_band_k: Optional[int],
    ) -> Tuple[Optional[SSTSolution], Optional[int], Optional[SSTSolution], Optional[int]]:
        return staged.compute_interlaminar_optima(
            self,
            solve_with_retry=solve_with_retry,
            explain_infeasibility=explain_infeasibility,
            time_limit_s=time_limit_s,
            adjacency_band_k=adjacency_band_k,
        )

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
        return staged.solve_polish_epsilon_delta(
            self,
            solve_with_retry=solve_with_retry,
            hints=hints,
            explain_infeasibility=explain_infeasibility,
            time_limit_s=time_limit_s,
            adjacency_band_k=adjacency_band_k,
            collect_stats=collect_stats,
            use_lns=use_lns,
            soft_names=soft_names,
            ib_star=ib_star,
            total_bound=total_bound,
        )

    def _evaluate_fixed_solution(
        self,
        grid: List[List[str]],
        adjacency_band_k: Optional[int],
        collect_stats: bool,
        notes: Optional[Dict[str, str]] = None,
    ) -> SSTSolution:
        return staged.evaluate_fixed_solution(
            self,
            grid,
            adjacency_band_k=adjacency_band_k,
            collect_stats=collect_stats,
            notes=notes,
        )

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
        validate_inputs: bool = True,
        solution_callback_factory=None,
        *,
        enable_objective: bool = True,
        enumerate_all_solutions: bool = False,
        on_solver_created: Optional[Callable[[cp_model.CpSolver], None]] = None,
        bans: Optional[List[Dict[str, Any]]] = None,
        enforce_target_counts: bool = True,
        count_deviation_targets: Optional[Sequence[object]] = None,
        count_deviation_weight: int = 1,
    ) -> SSTSolution:
        if validate_inputs and enforce_target_counts:
            errors = InputValidator.validate_feasibility(
                T=self.T,
                locks=self.locks,
                targets=self.targets,
                rules=self.rules,
                counts_semantics=self.counts_semantics,
            )
            if errors:
                return SSTSolution(
                    status="INFEASIBLE",
                    objective_value=None,
                    grid=[],
                    rule_report={},
                    notes={"validation_errors": "; ".join(errors)},
                    infeasible_assumptions=errors,
                )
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

        model: cp_model.CpModel
        if collect_stats:
            model = _CountingCpModel()
        else:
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
            "target_counts": self.targets,
            "counts_semantics": self.counts_semantics,
            "enforce_target_counts": bool(enforce_target_counts),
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

        assumption_fn, assumption_labels = assumption_context(
            model, explain_infeasibility
        )

        self._add_core_constraints(model, vars, data, assumption_fn)
        if fixed_grid is not None:
            self._apply_fixed_grid(model, vars, data, fixed_grid)
        else:
            self._apply_hints(model, vars, hints or {}, data)

        if bans:
            self._apply_no_good_bans(model, vars, data, bans)

        penalty_map: Dict[str, List[Tuple[cp_model.IntVar, int]]] = {}
        notes: Dict[str, str] = {}

        def _append_note(key: str, message: str) -> None:
            existing = notes.get(key)
            notes[key] = f"{existing}; {message}" if existing else message

        coupling_rules = [
            rule
            for rule in rules_to_apply
            if isinstance(rule, CouplingRule) and rule.config.enabled
        ]
        if coupling_rules:
            plus_idx = ANGLE_INDEX["+45"]
            minus_idx = ANGLE_INDEX["-45"]

            any_coupling_hard = any(
                rule.config.mode.upper() == "HARD" for rule in coupling_rules
            )
            if any_coupling_hard:
                missing_opposites = []
                for p in range(self.P):
                    plus_count = int(self.targets[p][plus_idx])
                    minus_count = int(self.targets[p][minus_idx])
                    if plus_count > 0 and minus_count == 0:
                        missing_opposites.append(f"panel {p} has +45={plus_count} but -45=0")
                    elif minus_count > 0 and plus_count == 0:
                        missing_opposites.append(f"panel {p} has -45={minus_count} but +45=0")
                if missing_opposites:
                    _append_note(
                        "Coupling",
                        "Coupling(HARD) likely infeasible because a panel has only one of +/-45: "
                        + "; ".join(missing_opposites)
                        + ".",
                    )

            disorient_hard_rules = [
                rule
                for rule in rules_to_apply
                if isinstance(rule, GeneralDisorientationRule)
                and rule.config.enabled
                and rule.config.mode.upper() == "HARD"
            ]
            for disorient in disorient_hard_rules:
                try:
                    allowed = disorient._allowed_pairs()
                except Exception:
                    continue
                if (plus_idx, minus_idx) not in allowed:
                    _append_note(
                        "Coupling",
                        "GeneralDisorientation(HARD) forbids +45/-45 adjacency, but Coupling prefers +/-45 neighbors after DROP removal. "
                        "Consider enabling allow_pm45_adjacency, increasing max_delta_deg (e.g. 90), or overriding allowed_pairs/allowed_matrix.",
                    )
                    break

        for rule in rules_to_apply:
            if not rule.config.enabled:
                continue
            mode = rule.config.mode.upper()
            if mode == "HARD":
                if not rule.supports_hard and rule.supports_soft:
                    penalty_map[rule.name] = rule.add_soft(model, vars, data)
                    notes[rule.name] = "HARD not supported; applied as SOFT."
                    continue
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
                        assumption = assumption_fn(f"hard_rule:{rule.name}")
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
                            assumption = assumption_fn(f"hard_rule:{rule.name}")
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

            rule_notes = getattr(rule, "notes", None)
            if rule_notes:
                note_text = "; ".join(str(note) for note in rule_notes if note)
                if note_text:
                    existing = notes.get(rule.name)
                    notes[rule.name] = (
                        f"{existing}; {note_text}" if existing else note_text
                    )

        if symmetry_elided:
            notes["Symmetry"] = "Enforced by half-laminate formulation."
            penalty_map.setdefault("Symmetry", [])

        if count_deviation_targets is not None:
            normalized_targets = self._normalize_targets(count_deviation_targets)
            deviation_weight = max(1, int(count_deviation_weight))
            deviation_penalties: List[Tuple[cp_model.IntVar, int]] = []
            count_theta = vars["count_theta"]
            for p in range(self.P):
                for a in range(4):
                    target = int(normalized_targets[p][a])
                    diff = model.NewIntVar(
                        0,
                        int(self.T[p]),
                        f"panel_count_deviation_{p}_{a}",
                    )
                    model.AddAbsEquality(diff, count_theta[p][a] - target)
                    deviation_penalties.append((diff, deviation_weight))
            penalty_map["PanelCountDeviation"] = deviation_penalties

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

        has_objective_in_model = bool(
            enable_objective and objective_terms and stage_name != "feasible"
        )
        if has_objective_in_model:
            model.Minimize(sum(weight * var for var, weight in objective_terms))

        solver = cp_model.CpSolver()
        if enumerate_all_solutions:
            if has_objective_in_model:
                raise ValueError("enumerate_all_solutions requires objective disabled.")
            solver.parameters.enumerate_all_solutions = True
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

        if on_solver_created is not None:
            on_solver_created(solver)

        if solution_callback_factory is not None:
            callback = solution_callback_factory(
                vars,
                data,
                objective_terms,
                stage_name,
                penalty_map=penalty_map,
                has_objective=has_objective_in_model,
            )
            if enumerate_all_solutions:
                status = solver.SearchForAllSolutions(model, callback)
            else:
                status = solver.solve(model, callback)
        else:
            status = solver.solve(model)
        status_name = solver.StatusName(status)
        infeasible_assumptions = collect_infeasible_assumptions(
            solver, assumption_labels, explain_infeasibility
        )

        if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            grid = self._extract_grid(solver, vars, data)
            objective_value = (
                int(solver.ObjectiveValue())
                if has_objective_in_model
                else 0
            )
        else:
            grid = []
            objective_value = None
            hard_names = [
                rule.name
                for rule in rules_to_apply
                if rule.config.enabled and rule.config.mode.upper() == "HARD"
            ]
            if hard_names and "DropOffPairing" in hard_names and (
                "DropOffSymmetry" in hard_names or "Symmetry" in hard_names
            ):
                notes.setdefault(
                    "infeasible_hint",
                    "INFEASIBLE with hard rules "
                    f"{', '.join(sorted(hard_names))}. Boeing guidance notes drop-off symmetry/balance "
                    "can conflict for multiple +/-45 drop couples; consider relaxing one rule.",
                )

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
            entry = {"penalty": penalty_sum, "count": count_sum}
            entry["enabled"] = bool(rule.config.enabled)
            component_penalties = getattr(rule, "component_penalties", None)
            if component_penalties and status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
                components = {}
                component_weights = getattr(rule, "component_weights", {}) or {}
                for comp_name, items in component_penalties.items():
                    comp_penalty = 0
                    comp_count = 0
                    for var, weight in items:
                        val = int(solver.Value(var))
                        comp_penalty += val * weight
                        comp_count += val
                    components[comp_name] = {
                        "penalty": comp_penalty,
                        "count": comp_count,
                        "terms": len(items),
                        "effective_weight": int(component_weights.get(comp_name, 0)),
                    }
                if components:
                    entry["components"] = components
            strategy_id = getattr(rule, "strategy_id", None)
            if strategy_id:
                entry["strategy_id"] = strategy_id
            strategy_id_normalized = getattr(rule, "strategy_id_normalized", None)
            if strategy_id_normalized is not None:
                entry["strategy_id_normalized"] = str(strategy_id_normalized)
            strategy_id_raw = getattr(rule, "strategy_id_raw", None)
            if strategy_id_raw is not None:
                entry["strategy_id_raw"] = strategy_id_raw
            base_weight_raw = getattr(rule, "base_weight_raw", None)
            if base_weight_raw is not None:
                entry["base_weight_raw"] = int(base_weight_raw)
            base_weight_effective = getattr(rule, "base_weight_effective", None)
            if base_weight_effective is not None:
                entry["base_weight_effective"] = int(base_weight_effective)
            same_angle_order_terms = getattr(rule, "same_angle_order_terms", None)
            if same_angle_order_terms is not None:
                entry["same_angle_order_terms"] = int(same_angle_order_terms)
            package_terms = getattr(rule, "package_terms", None)
            if package_terms is not None:
                entry["package_terms"] = int(package_terms)
            surface_terms = getattr(rule, "surface_terms", None)
            if surface_terms is not None:
                entry["surface_terms"] = int(surface_terms)
            sawtooth_terms = getattr(rule, "sawtooth_terms", None)
            if sawtooth_terms is not None:
                entry["sawtooth_terms"] = int(sawtooth_terms)
            angle_sawtooth_terms = getattr(rule, "angle_sawtooth_terms", None)
            if angle_sawtooth_terms is not None:
                entry["angle_sawtooth_terms"] = int(angle_sawtooth_terms)
            component_ids = getattr(rule, "component_ids", None)
            if component_ids:
                entry["components_active"] = list(component_ids)
            rule_notes = getattr(rule, "notes", None)
            if rule_notes:
                entry["notes"] = list(rule_notes)
            rule_report[rule.name] = entry

        if symmetry_elided and "Symmetry" not in rule_report:
            rule_report["Symmetry"] = {"penalty": 0, "count": 0}

        for name, penalties in penalty_map.items():
            if name in rule_report:
                continue
            penalty_sum = 0
            count_sum = 0
            if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
                for var, weight in penalties:
                    val = int(solver.Value(var))
                    penalty_sum += val * weight
                    count_sum += val
            rule_report[name] = {
                "penalty": penalty_sum,
                "count": count_sum,
            }

        return SSTSolution(
            status=status_name,
            objective_value=objective_value,
            grid=grid,
            rule_report=rule_report,
            notes=notes,
            infeasible_assumptions=infeasible_assumptions,
            stats=stats,
        )

    def _apply_no_good_bans(
        self,
        model: cp_model.CpModel,
        vars: Dict[str, Any],
        data: Dict[str, Any],
        bans: List[Dict[str, Any]],
    ) -> None:
        """Apply no-good bans that prevent exact repeats of a streamed best solution."""
        from sst.model.no_good import add_no_good_constraint

        angle = vars.get("angle")
        active = vars.get("active")
        if not isinstance(angle, list) or not isinstance(active, list):
            raise ValueError("Bans require angle/active model variables.")

        R_model = int(data.get("R", len(angle)) or 0)
        P = int(data.get("P", 0) or 0)
        if R_model <= 0 or P <= 0:
            raise ValueError("Invalid model dimensions for bans.")
        if len(angle) != R_model:
            raise ValueError(
                f"Ban row mismatch: angle has {len(angle)} vars, expected {R_model}."
            )
        if len(active) != R_model:
            raise ValueError(
                f"Ban row mismatch: active has {len(active)} rows, expected {R_model}."
            )

        for ban_idx, ban in enumerate(bans):
            if not isinstance(ban, dict):
                raise ValueError("Each ban must be an object.")
            raw_active = ban.get("active")
            raw_angles = ban.get("angle")
            if not isinstance(raw_active, list) or len(raw_active) != R_model:
                raise ValueError("Ban.active must be a list of length R_model.")
            if not isinstance(raw_angles, list) or len(raw_angles) != R_model:
                raise ValueError("Ban.angle must be a list of length R_model.")

            assignments: List[Tuple[cp_model.IntVar, int]] = []
            for r in range(R_model):
                row_active = raw_active[r]
                if not isinstance(row_active, list) or len(row_active) != P:
                    raise ValueError("Ban.active rows must match panel count.")
                any_active = False
                for p in range(P):
                    try:
                        val = int(row_active[p])
                    except Exception:
                        raise ValueError("Ban.active values must be ints.") from None
                    if val not in (0, 1):
                        raise ValueError("Ban.active values must be 0/1.")
                    if val == 1:
                        any_active = True
                    assignments.append((active[r][p], val))

                if not any_active:
                    # Entire row dropped across all panels: angle doesn't affect the UI grid.
                    continue

                angle_val = raw_angles[r]
                if angle_val is None:
                    raise ValueError("Ban.angle cannot be null when a row has active plies.")
                try:
                    a = int(angle_val)
                except Exception:
                    raise ValueError("Ban.angle values must be ints or null.") from None
                assignments.append((angle[r], a))

            add_no_good_constraint(model, assignments, name_prefix=f"ban_{ban_idx}")

    def _build_variables(self, model: cp_model.CpModel, data):
        return build_variables(model, data, self.P, self.T)

    def _needs_adjacency(self, rules: Sequence[Rule]) -> bool:
        for rule in rules:
            if not rule.config.enabled:
                continue
            if isinstance(rule, MaxGroupingRule) and rule.config.params.get(
                "assumption_friendly", False
            ):
                return True
            if isinstance(rule, CouplingRule):
                if rule._impl() == "legacy_adjacency":
                    return True
        return False

    def _build_adjacency(self, model: cp_model.CpModel, vars, data):
        return build_adjacency(model, vars, data)

    def _add_core_constraints(
        self, model: cp_model.CpModel, vars, data, assumption_fn=None
    ) -> None:
        add_core_constraints(
            model,
            vars,
            data,
            self.P,
            self.T,
            self.locks,
            _normalize_angle_value,
            _angle_to_str,
            _enforce_if,
            assumption_fn=assumption_fn,
        )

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


__all__ = ["SSTProblem"]
