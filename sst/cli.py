from __future__ import annotations

import argparse
import sys
import unittest
from typing import Optional, Sequence


def _load_solver_module(solver_module):
    if solver_module is not None:
        return solver_module
    import sst_cp_sat

    return sst_cp_sat


def main(
    argv: Optional[Sequence[str]] = None,
    test_module: str = "sst_cp_sat",
    solver_module=None,
) -> None:
    parser = argparse.ArgumentParser(description="SST CP-SAT prototype")
    parser.add_argument("--benchmark", action="store_true", help="Run benchmarks")
    parser.add_argument("--short", action="store_true", help="Run short benchmarks")
    parser.add_argument("--pareto", action="store_true", help="Run scenario A delta sweep")
    parser.add_argument(
        "--ib-it-check",
        action="store_true",
        help="Run Scenario A interlaminar sanity check",
    )
    args, remaining = parser.parse_known_args(argv)

    solver = _load_solver_module(solver_module)

    if args.benchmark:
        solver.run_benchmarks(short=args.short, verbose=True)
        sys.exit(0)
    if args.pareto:
        solver.run_scenario_a_pareto()
        sys.exit(0)
    if args.ib_it_check:
        solver.run_scenario_a_interlaminar_check()
        sys.exit(0)

    unittest.main(module=test_module, argv=[sys.argv[0]] + remaining)


if __name__ == "__main__":
    main()
