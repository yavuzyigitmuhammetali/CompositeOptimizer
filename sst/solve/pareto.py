from __future__ import annotations

from typing import Dict, List, Optional, Sequence

from sst.model.types import RuleConfig, SSTSolution
from sst.rules.balance import BalanceRule
from sst.rules.coupling import CouplingRule
from sst.rules.dropoff_uniform import DropOffUniformRule
from sst.rules.external_plies import ExternalPliesRule
from sst.rules.interlaminar import InterlaminarShearRule
from sst.rules.max_grouping import MaxGroupingRule
from sst.rules.orientation_percentage import OrientationPercentageRule
from sst.rules.regular_distribution import RegularDistributionRule
from sst.rules.symmetry import SymmetryRule
from sst.solve.problem import SSTProblem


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
    problem = SSTProblem(
        T=T, targets=targets, rules=rules, num_search_workers=1, random_seed=1
    )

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
        fallback_grid = (
            sol_total.grid if sol_total and sol_total.grid else sol_band.grid
        )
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
    problem = SSTProblem(
        T=T, targets=targets, rules=rules, num_search_workers=1, random_seed=1
    )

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


__all__ = ["run_scenario_a_interlaminar_check", "run_scenario_a_pareto"]
