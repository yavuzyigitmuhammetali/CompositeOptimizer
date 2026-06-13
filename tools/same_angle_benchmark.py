from __future__ import annotations

import os
import sys
import time
from typing import Dict, List, Optional

ROOT = os.path.dirname(os.path.dirname(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from ortools.sat.python import cp_model  # noqa: E402

from sst_cp_sat import (  # noqa: E402
    BalanceRule,
    MaxGroupingRule,
    RuleConfig,
    SameAngleAdjacencyRule,
    SSTProblem,
)


class FirstSolutionTimer(cp_model.CpSolverSolutionCallback):
    def __init__(self, start_time: float) -> None:
        super().__init__()
        self._start_time = start_time
        self.first_solution_s: Optional[float] = None

    def OnSolutionCallback(self) -> None:
        if self.first_solution_s is None:
            self.first_solution_s = time.perf_counter() - self._start_time
            self.StopSearch()


def _build_problem(*, include_same_angle: bool) -> SSTProblem:
    T = [8, 7, 6, 5, 5, 4, 3, 2]
    targets: List[Dict[str, int]] = [
        {"0": 2, "90": 2, "+45": 2, "-45": 2},
        {"0": 2, "90": 2, "+45": 2, "-45": 1},
        {"0": 2, "90": 2, "+45": 1, "-45": 1},
        {"0": 2, "90": 1, "+45": 1, "-45": 1},
        {"0": 2, "90": 1, "+45": 1, "-45": 1},
        {"0": 1, "90": 1, "+45": 1, "-45": 1},
        {"0": 1, "90": 1, "+45": 1, "-45": 0},
        {"0": 1, "90": 1, "+45": 0, "-45": 0},
    ]
    rules = [
        BalanceRule(RuleConfig(mode="SOFT", weight=1)),
        MaxGroupingRule(RuleConfig(mode="HARD", params={"max_group": 3})),
    ]
    if include_same_angle:
        rules.append(SameAngleAdjacencyRule(RuleConfig(mode="SOFT", weight=1)))
    return SSTProblem(
        T=T,
        targets=targets,
        rules=rules,
        num_search_workers=1,
        random_seed=1,
    )


def _run_case(
    label: str, *, include_same_angle: bool, time_limit_s: float
) -> Dict[str, object]:
    problem = _build_problem(include_same_angle=include_same_angle)
    start = time.perf_counter()
    timer = FirstSolutionTimer(start)

    def callback_factory(vars, data, objective_terms, stage_name, **_kwargs):
        return timer

    sol = problem.solve(
        stage="polish",
        time_limit_s=time_limit_s,
        solution_callback_factory=callback_factory,
        explain_infeasibility=False,
    )
    runtime_s = time.perf_counter() - start
    return {
        "label": label,
        "status": sol.status,
        "first_solution_s": timer.first_solution_s,
        "runtime_s": runtime_s,
    }


def run_same_angle_benchmark(time_limit_s: float = 0.5) -> List[Dict[str, object]]:
    results = []
    results.append(
        _run_case(
            "before_no_same_angle",
            include_same_angle=False,
            time_limit_s=time_limit_s,
        )
    )
    results.append(
        _run_case(
            "after_same_angle",
            include_same_angle=True,
            time_limit_s=time_limit_s,
        )
    )
    return results


def _format_seconds(value: Optional[float]) -> str:
    if value is None:
        return "n/a"
    return f"{value:.4f}s"


def main() -> None:
    results = run_same_angle_benchmark()
    print("SameAngleAdjacency time-to-first-solution benchmark (8 panels)")
    for result in results:
        print(
            f"{result['label']}: status={result['status']} "
            f"first_solution={_format_seconds(result['first_solution_s'])} "
            f"total={_format_seconds(result['runtime_s'])}"
        )

    before = results[0]["first_solution_s"]
    after = results[1]["first_solution_s"]
    if before is not None and after is not None:
        delta = after - before
        ratio = after / before if before > 0 else None
        ratio_text = "n/a" if ratio is None else f"{ratio:.2f}x"
        print(f"delta={_format_seconds(delta)} ratio={ratio_text}")


if __name__ == "__main__":
    main()
