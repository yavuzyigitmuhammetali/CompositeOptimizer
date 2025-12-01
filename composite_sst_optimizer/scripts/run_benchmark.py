#!/usr/bin/env python
"""
Command-line benchmark runner.

Usage:
    python scripts/run_benchmark.py --quick         # Quick verification
    python scripts/run_benchmark.py --full          # Full 30-run benchmark
    python scripts/run_benchmark.py --runs 10       # Custom number of runs
"""
import argparse
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from composite_sst_optimizer.src.core.benchmark import (
    run_quick_benchmark,
    run_full_benchmark,
    run_all_quick_tests,
    BenchmarkConfig,
    BenchmarkRunner
)


def main():
    parser = argparse.ArgumentParser(description="Run SST Optimizer Benchmark")
    
    parser.add_argument("--quick", action="store_true",
                       help="Run quick verification (5 runs, 100 generations)")
    parser.add_argument("--full", action="store_true",
                       help="Run full benchmark (30 runs, 500 generations)")
    parser.add_argument("--verify", action="store_true",
                       help="Run quick verification tests only")
    
    parser.add_argument("--runs", type=int, default=30,
                       help="Number of optimization runs")
    parser.add_argument("--generations", type=int, default=500,
                       help="Max generations per run")
    parser.add_argument("--population", type=int, default=100,
                       help="Population size")
    
    parser.add_argument("--quiet", action="store_true",
                       help="Suppress verbose output")
    parser.add_argument("--output", type=str, default="benchmark_results",
                       help="Output directory for results")
    
    args = parser.parse_args()
    
    verbose = not args.quiet
    
    if args.verify:
        success = run_all_quick_tests(verbose=verbose)
        sys.exit(0 if success else 1)
    
    if args.quick:
        print("\n🚀 Running QUICK benchmark (5 runs, 100 generations)...\n")
        results = run_quick_benchmark(n_runs=5, max_generations=100, verbose=verbose)
    
    elif args.full:
        print("\n🚀 Running FULL benchmark (30 runs, 500 generations)...\n")
        results = run_full_benchmark(n_runs=30, max_generations=500, verbose=verbose)
    
    else:
        print(f"\n🚀 Running custom benchmark ({args.runs} runs, {args.generations} generations)...\n")
        
        config = BenchmarkConfig(
            n_runs=args.runs,
            max_generations=args.generations,
            population_size=args.population,
            verbose=verbose,
            save_results=True,
            output_dir=args.output
        )
        
        runner = BenchmarkRunner()
        results = runner.run(config)
    
    # Print summary
    print(results.summary())
    
    # Return exit code based on success rate
    if results.success_rate >= 0.8:
        print("✅ BENCHMARK PASSED (≥80% success rate)")
        sys.exit(0)
    else:
        print("❌ BENCHMARK FAILED (<80% success rate)")
        sys.exit(1)


if __name__ == "__main__":
    main()
