from __future__ import annotations

import time
from typing import Dict, List

from sst.model.types import ANGLE_STRINGS, RuleConfig, SSTSolution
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


def _build_benchmark_rules(
    symmetry_mode: str,
    adjacency_on: bool,
    regular_on: bool,
    max_group: int,
):
    rules = [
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
        rules.append(
            RegularDistributionRule(RuleConfig(enabled=True, mode="SOFT", weight=1))
        )
    return rules


def run_benchmarks(short: bool = False, verbose: bool = True) -> List[Dict]:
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
            targets = _complete_targets(case["T"], case["targets"])
            problem = SSTProblem(
                T=case["T"],
                locks=case["locks"],
                targets=targets,
                rules=rules,
                time_limit_s=0.05 if short else 0.1,
            )
            start = time.perf_counter()
            sol = problem.solve(
                stage="polish", collect_stats=True, explain_infeasibility=False
            )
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


def _complete_targets(
    T: List[int], targets: Optional[List[Dict[str, int]]]
) -> List[Dict[str, int]]:
    if targets is None:
        targets = [{} for _ in T]
    if len(targets) != len(T):
        raise ValueError("targets length must match panel count")
    completed: List[Dict[str, int]] = []
    for p, t in enumerate(T):
        counts = {angle: 0 for angle in ANGLE_STRINGS}
        for key, val in targets[p].items():
            counts[str(key)] = int(val)
        remaining = t - sum(counts.values())
        if remaining < 0:
            raise ValueError(f"Panel {p} targets exceed T={t}.")
        counts["0"] += remaining
        completed.append(counts)
    return completed


__all__ = ["run_benchmarks"]
