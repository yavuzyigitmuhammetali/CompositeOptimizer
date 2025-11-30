"""
Benchmark - Performance testing.

Run with: python -m src.demo.benchmark
"""
import time
from ..api.facade import CompositeOptimizer


def benchmark_configuration(
    ply_counts: list,
    generations: int,
    population: int
) -> dict:
    """Run benchmark for a configuration."""
    optimizer = CompositeOptimizer()
    optimizer.settings.population_size = population
    optimizer.setup_panels(ply_counts)
    
    start = time.time()
    gen_times = []
    last_gen_time = start
    
    for progress in optimizer.optimize():
        now = time.time()
        gen_times.append(now - last_gen_time)
        last_gen_time = now
        
        if progress.generation >= generations:
            optimizer.stop()
            break
    
    total_time = time.time() - start
    
    return {
        "panels": len(ply_counts),
        "max_plies": max(ply_counts),
        "population": population,
        "generations": generations,
        "total_time": total_time,
        "avg_gen_time": sum(gen_times) / len(gen_times) if gen_times else 0,
        "final_fitness": optimizer.get_best_fitness(),
        "gens_per_second": generations / total_time
    }


def main():
    print("=" * 60)
    print("COMPOSITE SST OPTIMIZER - BENCHMARK")
    print("=" * 60)
    
    configurations = [
        # (ply_counts, generations, population)
        ([16, 14, 12], 50, 50),
        ([16, 14, 12], 50, 100),
        ([20, 18, 16, 14, 12], 50, 50),
        ([20, 18, 16, 14, 12], 50, 100),
        ([24, 22, 20, 18, 16, 14], 50, 100),
    ]
    
    results = []
    
    print("\nRunning benchmarks...\n")
    
    for ply_counts, gens, pop in configurations:
        print(f"Config: {ply_counts}, {gens} gens, pop={pop}...", end=" ", flush=True)
        
        result = benchmark_configuration(ply_counts, gens, pop)
        results.append(result)
        
        print(f"Done! {result['total_time']:.2f}s, {result['gens_per_second']:.1f} gen/s")
    
    # Summary
    print("\n" + "=" * 60)
    print("BENCHMARK RESULTS")
    print("=" * 60)
    print(f"{ 'Panels':<8} { 'Plies':<8} { 'Pop':<8} { 'Time':<10} { 'Gen/s':<10} { 'Fitness':<10}")
    print("-" * 60)
    
    for r in results:
        print(f"{r['panels']:<8} {r['max_plies']:<8} {r['population']:<8} "
              f"{r['total_time']:<10.2f} {r['gens_per_second']:<10.1f} {r['final_fitness']:<10.2f}")
    
    print("=" * 60)


if __name__ == "__main__":
    main()
