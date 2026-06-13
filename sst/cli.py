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
    parser.add_argument(
        "--pareto", action="store_true", help="Run scenario A delta sweep"
    )
    parser.add_argument(
        "--ib-it-check",
        action="store_true",
        help="Run Scenario A interlaminar sanity check",
    )
    args, remaining = parser.parse_known_args(argv)

    solver = _load_solver_module(solver_module)

    if args.benchmark:
        from sst.solve.benchmark import run_benchmarks

        run_benchmarks(short=args.short, verbose=True)
        sys.exit(0)
    if args.pareto:
        from sst.solve.pareto import run_scenario_a_pareto

        run_scenario_a_pareto()
        sys.exit(0)
    if args.ib_it_check:
        from sst.solve.pareto import run_scenario_a_interlaminar_check

        run_scenario_a_interlaminar_check()
        sys.exit(0)

    verbosity = 1
    if "-v" in remaining or "--verbose" in remaining:
        verbosity = 2
    if "-q" in remaining or "--quiet" in remaining:
        verbosity = 0
    suite = unittest.defaultTestLoader.discover("tests")
    result = unittest.TextTestRunner(verbosity=verbosity).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)


if __name__ == "__main__":
    main()
