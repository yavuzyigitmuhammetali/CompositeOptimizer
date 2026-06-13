from __future__ import annotations

import time
from typing import Dict, List, Optional, Sequence, Set, Tuple

from sst.model.types import SSTSolution
from sst.rules.interlaminar import InterlaminarShearRule


def _rule_count(sol: SSTSolution, name: str) -> Optional[int]:
    report = sol.rule_report.get(name)
    if report is None:
        return None
    return report.get("count")


def _solve_rule_min(
    problem,
    *,
    solve_with_retry,
    rule_name: str,
    hints: Optional[Dict],
    explain_infeasibility: bool,
    time_limit_s: Optional[float],
    adjacency_band_k: Optional[int],
    collect_stats: bool,
    use_lns: bool,
    penalty_equalities: Dict[str, int],
    include_soft_rules: Set[str],
) -> SSTSolution:
    return solve_with_retry(
        require_optimal=False,
        hints=hints,
        explain_infeasibility=explain_infeasibility,
        stage="polish",
        use_lns=use_lns,
        time_limit_s=time_limit_s,
        adjacency_band_k=adjacency_band_k,
        collect_stats=collect_stats,
        objective_rule_names=[rule_name],
        objective_use_count={rule_name},
        penalty_equalities=penalty_equalities,
        include_soft_rules=include_soft_rules,
    )


def solve_staged(
    problem,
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
        rules_stage = problem._rules_for_stage(stage, problem.rules)
        hard_interlaminar = any(
            isinstance(rule, InterlaminarShearRule)
            and rule.config.enabled
            and rule.config.mode.upper() == "HARD"
            for rule in rules_stage
        )
        band_for_stage = (
            adjacency_band_k if stage == "polish" or hard_interlaminar else None
        )
        soft_interlaminar = any(
            isinstance(rule, InterlaminarShearRule)
            and rule.config.enabled
            and rule.config.mode.upper() == "SOFT"
            for rule in rules_stage
        )
        start = time.perf_counter()
        if stage == "polish" and soft_interlaminar:
            sol = solve_polish_lexi_multi(
                problem,
                hints=current_hint,
                explain_infeasibility=(stage == stages[0]),
                time_limit_s=(time_limits or {}).get(stage),
                adjacency_band_k=band_for_stage,
                collect_stats=collect_stage_stats,
                use_lns=use_lns_in_polish and stage == "polish",
                interlaminar_total_delta=interlaminar_total_delta,
            )
        else:
            sol = problem.solve(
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
                sol = problem.solve(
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


def solve_polish_lexi_multi(
    problem,
    hints: Optional[Dict],
    explain_infeasibility: bool,
    time_limit_s: Optional[float],
    adjacency_band_k: Optional[int],
    collect_stats: bool,
    use_lns: bool,
    interlaminar_total_delta: int,
) -> SSTSolution:
    rules_stage = problem._rules_for_stage("polish", problem.rules)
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
        return problem.solve(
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
        sol = problem.solve(**kwargs)
        if sol.status in ("OPTIMAL", "FEASIBLE"):
            if not require_optimal or sol.status == "OPTIMAL":
                return sol
        if time_limit_s is None:
            return sol
        retry_limit = max(float(time_limit_s), 2.0)
        if retry_limit <= float(time_limit_s) + 1e-9:
            return sol
        return problem.solve(**{**kwargs, "time_limit_s": retry_limit})

    sol_band, ib_star, sol_total, it_star = compute_interlaminar_optima(
        problem,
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
        return evaluate_fixed_solution(
            problem,
            sol_band.grid,
            adjacency_band_k=adjacency_band_k,
            collect_stats=collect_stats,
            notes=notes,
        )
    notes["eps_it"] = str(it_star)
    total_bound = it_star + max(0, int(interlaminar_total_delta))
    notes["eps_total_bound"] = str(total_bound)

    if "SameAngleAdjacency" not in soft_names:
        sol_final = solve_polish_epsilon_delta(
            problem,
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
            return evaluate_fixed_solution(
                problem,
                sol_total.grid,
                adjacency_band_k=adjacency_band_k,
                collect_stats=collect_stats,
                notes=notes,
            )
        sol_final.notes.update(notes)
        return sol_final

    base_equalities = {
        "InterlaminarShear": ib_star,
        "InterlaminarShearTotal": it_star,
    }
    current_hint = {"grid": sol_total.grid} if sol_total.grid else hints
    include_base = {"InterlaminarShear"}

    external_best = None
    if "ExternalPlies" in soft_names:
        sol_external = _solve_rule_min(
            problem,
            solve_with_retry=solve_with_retry,
            rule_name="ExternalPlies",
            hints=current_hint,
            explain_infeasibility=False,
            time_limit_s=time_limit_s,
            adjacency_band_k=adjacency_band_k,
            collect_stats=collect_stats,
            use_lns=False,
            penalty_equalities=base_equalities,
            include_soft_rules=include_base | {"ExternalPlies"},
        )
        if sol_external.status in ("OPTIMAL", "FEASIBLE"):
            external_best = _rule_count(sol_external, "ExternalPlies")
            current_hint = {"grid": sol_external.grid}
        else:
            external_best = _rule_count(sol_total, "ExternalPlies")
    if external_best is not None:
        base_equalities["ExternalPlies"] = external_best
        notes["lexi_external"] = str(external_best)

    drop_best = None
    if "DropOffUniform" in soft_names:
        sol_drop = _solve_rule_min(
            problem,
            solve_with_retry=solve_with_retry,
            rule_name="DropOffUniform",
            hints=current_hint,
            explain_infeasibility=False,
            time_limit_s=time_limit_s,
            adjacency_band_k=adjacency_band_k,
            collect_stats=collect_stats,
            use_lns=False,
            penalty_equalities=base_equalities,
            include_soft_rules=include_base | {"ExternalPlies", "DropOffUniform"},
        )
        if sol_drop.status in ("OPTIMAL", "FEASIBLE"):
            drop_best = _rule_count(sol_drop, "DropOffUniform")
            current_hint = {"grid": sol_drop.grid}
        else:
            drop_best = _rule_count(sol_total, "DropOffUniform")
    if drop_best is not None:
        base_equalities["DropOffUniform"] = drop_best
        notes["lexi_drop"] = str(drop_best)

    same_best = None
    sol_same = _solve_rule_min(
        problem,
        solve_with_retry=solve_with_retry,
        rule_name="SameAngleAdjacency",
        hints=current_hint,
        explain_infeasibility=False,
        time_limit_s=time_limit_s,
        adjacency_band_k=adjacency_band_k,
        collect_stats=collect_stats,
        use_lns=False,
        penalty_equalities=base_equalities,
        include_soft_rules=include_base
        | {"ExternalPlies", "DropOffUniform", "SameAngleAdjacency"},
    )
    if sol_same.status in ("OPTIMAL", "FEASIBLE"):
        same_best = _rule_count(sol_same, "SameAngleAdjacency")
        current_hint = {"grid": sol_same.grid}
    else:
        same_best = _rule_count(sol_total, "SameAngleAdjacency")
    if same_best is not None:
        base_equalities["SameAngleAdjacency"] = same_best
        notes["lexi_same"] = str(same_best)

    objective_order = ["Coupling", "RegularDistribution"]
    objective_names = [name for name in objective_order if name in soft_names]
    for name in soft_names:
        if name in (
            "InterlaminarShear",
            "ExternalPlies",
            "DropOffUniform",
            "SameAngleAdjacency",
        ):
            continue
        if name not in objective_names:
            objective_names.append(name)

    if not objective_names:
        sol_final = (
            sol_same if sol_same.status in ("OPTIMAL", "FEASIBLE") else sol_total
        )
        sol_final.notes.update(notes)
        return sol_final

    include_set = (
        set(objective_names) | set(base_equalities.keys()) | {"InterlaminarShear"}
    )
    sol_final = solve_with_retry(
        require_optimal=False,
        hints=current_hint,
        explain_infeasibility=False,
        stage="polish",
        use_lns=use_lns,
        time_limit_s=time_limit_s,
        adjacency_band_k=adjacency_band_k,
        collect_stats=collect_stats,
        objective_rule_names=objective_names,
        penalty_equalities=base_equalities,
        include_soft_rules=include_set,
    )
    if sol_final.status not in ("OPTIMAL", "FEASIBLE"):
        return evaluate_fixed_solution(
            problem,
            sol_total.grid,
            adjacency_band_k=adjacency_band_k,
            collect_stats=collect_stats,
            notes=notes,
        )
    sol_final.notes.update(notes)
    return sol_final


def compute_interlaminar_optima(
    problem,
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

    fallback_total = problem.solve(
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


def solve_polish_epsilon_delta(
    problem,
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
        "SameAngleAdjacency",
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


def evaluate_fixed_solution(
    problem,
    grid: List[List[str]],
    adjacency_band_k: Optional[int],
    collect_stats: bool,
    notes: Optional[Dict[str, str]] = None,
) -> SSTSolution:
    sol = problem.solve(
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


__all__ = [
    "compute_interlaminar_optima",
    "evaluate_fixed_solution",
    "solve_polish_epsilon_delta",
    "solve_polish_lexi_multi",
    "solve_staged",
]
