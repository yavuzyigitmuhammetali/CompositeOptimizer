#!/usr/bin/env python3
"""
HPC PERFORMANCE BENCHMARK - Composite Laminate Optimizer

Measures baseline performance and tracks optimizations:
- Population: 500 individuals
- Generations: 20
- Panels: 5 (40/38/36/34/32 plies)

Tracks:
- Total execution time
- Time per generation
- Fitness evaluation time vs mutation time
- Memory usage

Usage:
    python tests/benchmark_performance.py [--baseline|--optimized]
"""

import numpy as np
import time
import sys
from typing import Dict, List, Tuple
from core.matrix_model import MasterSequence
from core.rules import RuleConfig
from solver.ga_engine import HybridAnytimeGeneticOptimizer


class PerformanceTracker:
    """Track detailed performance metrics."""

    def __init__(self):
        self.fitness_times: List[float] = []
        self.mutation_times: List[float] = []
        self.generation_times: List[float] = []
        self.total_fitness_evals = 0
        self.total_mutations = 0

    def add_fitness_time(self, duration: float):
        self.fitness_times.append(duration)
        self.total_fitness_evals += 1

    def add_mutation_time(self, duration: float):
        self.mutation_times.append(duration)
        self.total_mutations += 1

    def add_generation_time(self, duration: float):
        self.generation_times.append(duration)

    def get_summary(self) -> Dict[str, float]:
        """Get performance summary statistics."""
        return {
            'total_time': sum(self.generation_times),
            'avg_gen_time': np.mean(self.generation_times),
            'avg_fitness_time': np.mean(self.fitness_times) if self.fitness_times else 0,
            'avg_mutation_time': np.mean(self.mutation_times) if self.mutation_times else 0,
            'total_fitness_evals': self.total_fitness_evals,
            'total_mutations': self.total_mutations,
            'fitness_time_fraction': sum(self.fitness_times) / sum(self.generation_times) if self.generation_times else 0,
            'mutation_time_fraction': sum(self.mutation_times) / sum(self.generation_times) if self.generation_times else 0,
        }


def setup_heavy_scenario() -> Tuple[MasterSequence, Dict[int, int], np.ndarray, RuleConfig]:
    """
    Setup heavy computational scenario:
    - 5 panels with tapering (40/38/36/34/32 plies)
    - Mixed constraints (some free, some fixed)
    - Realistic target distribution
    """
    # Master sequence (40 plies)
    master = MasterSequence.empty(max_plies=40, default_angle=0)

    # Panel ply counts (tapering)
    panel_ply_counts = {
        0: 40,  # Full height
        1: 38,
        2: 36,
        3: 34,
        4: 32,  # Thinnest
    }

    # Target counts per panel
    # Mix of constrained and free (-1) targets
    target_tensor = np.array([
        [12, 12, 8, 8],   # Panel 0: All constrained
        [-1, 11, 8, 7],   # Panel 1: 0° free
        [6, 11, 10, 9],   # Panel 2: Critical 6× 0°
        [-1, -1, 8, 8],   # Panel 3: 0° and 90° free
        [8, 8, 8, 8],     # Panel 4: Balanced
    ], dtype=np.int64)

    # Rules (realistic constraints)
    config = RuleConfig(
        symmetry_enforced=False,
        balance_enforced=True,
        ten_percent_rule=True,
        max_contiguity=4,
        disorientation_rule=True
    )

    return master, panel_ply_counts, target_tensor, config


def instrument_optimizer(optimizer: HybridAnytimeGeneticOptimizer, tracker: PerformanceTracker):
    """Monkey-patch optimizer to track timing."""

    original_calculate_fitness = optimizer._calculate_fitness
    original_smart_mutate = optimizer._smart_mutate

    def tracked_fitness(genome):
        start = time.perf_counter()
        result = original_calculate_fitness(genome)
        tracker.add_fitness_time(time.perf_counter() - start)
        return result

    def tracked_mutate(genome, allow_priority):
        start = time.perf_counter()
        result = original_smart_mutate(genome, allow_priority)
        tracker.add_mutation_time(time.perf_counter() - start)
        return result

    optimizer._calculate_fitness = tracked_fitness
    optimizer._smart_mutate = tracked_mutate


def run_benchmark(pop_size: int = 500, num_generations: int = 20) -> Dict[str, float]:
    """
    Run performance benchmark.

    Args:
        pop_size: Population size (default 500 for heavy load)
        num_generations: Number of generations to run

    Returns:
        Performance metrics dictionary
    """
    print("\n" + "=" * 70)
    print("HPC PERFORMANCE BENCHMARK")
    print("=" * 70)
    print(f"Configuration:")
    print(f"  Population Size: {pop_size}")
    print(f"  Generations: {num_generations}")
    print(f"  Panels: 5 (40/38/36/34/32 plies)")
    print("=" * 70 + "\n")

    # Setup
    master, panel_ply_counts, target_tensor, config = setup_heavy_scenario()

    # Create optimizer
    print("Creating optimizer...")
    optimizer = HybridAnytimeGeneticOptimizer(
        master_sequence=master,
        panel_ply_counts=panel_ply_counts,
        config=config,
        panel_target_counts=target_tensor,
        pop_size=pop_size,
        mutation_rate=0.1,
    )

    # Instrument for tracking
    tracker = PerformanceTracker()
    instrument_optimizer(optimizer, tracker)

    print(f"Optimizer created (pop_size={pop_size})")
    print(f"Starting benchmark...\n")

    # Warm-up JIT (if any)
    print("Warm-up (1 generation)...")
    optimizer.evolve(generations=1)
    tracker.generation_times.clear()  # Clear warm-up times

    # Main benchmark
    print(f"\nRunning {num_generations} generations...")
    benchmark_start = time.perf_counter()

    for gen in range(num_generations):
        gen_start = time.perf_counter()
        optimizer.evolve(generations=1)
        gen_time = time.perf_counter() - gen_start
        tracker.add_generation_time(gen_time)

        # Progress indicator
        if (gen + 1) % 5 == 0:
            best_fit = optimizer.best_fitness
            hard_penalty = -best_fit[0]
            print(f"  Gen {gen+1:3d}: {gen_time*1000:6.1f}ms | Hard penalty: {hard_penalty:.2f}")

    benchmark_time = time.perf_counter() - benchmark_start

    # Get summary
    summary = tracker.get_summary()

    # Print detailed results
    print("\n" + "=" * 70)
    print("BENCHMARK RESULTS")
    print("=" * 70)
    print(f"Total Time:               {summary['total_time']:.2f}s")
    print(f"Avg Time per Generation:  {summary['avg_gen_time']*1000:.2f}ms")
    print(f"Avg Fitness Eval Time:    {summary['avg_fitness_time']*1000:.4f}ms")
    print(f"Avg Mutation Time:        {summary['avg_mutation_time']*1000:.4f}ms")
    print(f"")
    print(f"Total Fitness Evals:      {summary['total_fitness_evals']}")
    print(f"Total Mutations:          {summary['total_mutations']}")
    print(f"")
    print(f"Time Breakdown:")
    print(f"  Fitness Evaluation:     {summary['fitness_time_fraction']*100:.1f}%")
    print(f"  Mutation:               {summary['mutation_time_fraction']*100:.1f}%")
    print(f"  Other (selection, etc): {(1 - summary['fitness_time_fraction'] - summary['mutation_time_fraction'])*100:.1f}%")
    print("=" * 70)

    # Final fitness
    best_fit = optimizer.best_fitness
    hard_penalty = -best_fit[0]
    soft_penalty = -best_fit[1]
    print(f"\nFinal Best Fitness: Hard={hard_penalty:.2f}, Soft={soft_penalty:.2f}")

    return summary


def main():
    """Run benchmark and save results."""
    import argparse

    parser = argparse.ArgumentParser(description='HPC Performance Benchmark')
    parser.add_argument('--mode', default='baseline', choices=['baseline', 'optimized'],
                       help='Benchmark mode (baseline or optimized)')
    parser.add_argument('--pop-size', type=int, default=500,
                       help='Population size (default: 500)')
    parser.add_argument('--generations', type=int, default=20,
                       help='Number of generations (default: 20)')

    args = parser.parse_args()

    print(f"\n{'='*70}")
    print(f"MODE: {args.mode.upper()}")
    print(f"{'='*70}")

    try:
        results = run_benchmark(pop_size=args.pop_size, num_generations=args.generations)

        # Save results to file
        output_file = f"benchmark_results_{args.mode}.txt"
        with open(output_file, 'w') as f:
            f.write(f"HPC PERFORMANCE BENCHMARK - {args.mode.upper()}\n")
            f.write("=" * 70 + "\n")
            f.write(f"Population Size: {args.pop_size}\n")
            f.write(f"Generations: {args.generations}\n")
            f.write(f"Total Time: {results['total_time']:.2f}s\n")
            f.write(f"Avg Time per Generation: {results['avg_gen_time']*1000:.2f}ms\n")
            f.write(f"Avg Fitness Eval Time: {results['avg_fitness_time']*1000:.4f}ms\n")
            f.write(f"Avg Mutation Time: {results['avg_mutation_time']*1000:.4f}ms\n")
            f.write(f"Fitness Time Fraction: {results['fitness_time_fraction']*100:.1f}%\n")
            f.write(f"Mutation Time Fraction: {results['mutation_time_fraction']*100:.1f}%\n")

        print(f"\n✅ Results saved to {output_file}")
        return 0

    except Exception as e:
        print(f"\n❌ Benchmark failed: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit(main())
