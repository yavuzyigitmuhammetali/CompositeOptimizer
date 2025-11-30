"""
Performance benchmarking suite.

Measures and compares performance of different implementations.
"""
import time
import numpy as np
from typing import Callable, Dict, List, Any
from dataclasses import dataclass, field


@dataclass
class BenchmarkResult:
    """Result of a single benchmark."""
    name: str
    iterations: int
    total_time: float
    mean_time: float
    std_time: float
    min_time: float
    max_time: float
    throughput: float  # Operations per second
    
    def __str__(self) -> str:
        return (
            f"{self.name}: {self.mean_time*1e6:.2f}μs ± {self.std_time*1e6:.2f}μs "
            f"({self.throughput:.0f} ops/sec)"
        )


@dataclass
class BenchmarkSuite:
    """Collection of benchmark results."""
    results: List[BenchmarkResult] = field(default_factory=list)
    
    def add(self, result: BenchmarkResult) -> None:
        self.results.append(result)
    
    def summary(self) -> str:
        lines = ["=" * 60, "BENCHMARK RESULTS", "=" * 60]
        for r in self.results:
            lines.append(str(r))
        lines.append("=" * 60)
        return "\n".join(lines)
    
    def speedup(self, baseline_name: str) -> Dict[str, float]:
        """Calculate speedup relative to baseline."""
        baseline = next((r for r in self.results if r.name == baseline_name), None)
        if baseline is None:
            return {}
        
        return {r.name: baseline.mean_time / r.mean_time for r in self.results}


def benchmark_function(
    func: Callable,
    args: tuple = (),
    kwargs: dict = None,
    iterations: int = 100,
    warmup: int = 5,
    name: str = None
) -> BenchmarkResult:
    """
    Benchmark a function.
    
    Args:
        func: Function to benchmark
        args: Positional arguments
        kwargs: Keyword arguments
        iterations: Number of iterations
        warmup: Warm-up iterations (excluded from timing)
        name: Benchmark name
        
    Returns:
        BenchmarkResult
    """
    kwargs = kwargs or {}
    name = name or func.__name__
    
    # Warm-up
    for _ in range(warmup):
        func(*args, **kwargs)
    
    # Timed runs
    times = []
    for _ in range(iterations):
        start = time.perf_counter()
        func(*args, **kwargs)
        end = time.perf_counter()
        times.append(end - start)
    
    times = np.array(times)
    
    return BenchmarkResult(
        name=name,
        iterations=iterations,
        total_time=times.sum(),
        mean_time=times.mean(),
        std_time=times.std(),
        min_time=times.min(),
        max_time=times.max(),
        throughput=1.0 / times.mean() if times.mean() > 0 else 0
    )


def run_constraint_benchmarks(pop_size: int = 1000, n_plies: int = 32) -> BenchmarkSuite:
    """
    Benchmark constraint checking implementations.
    
    Compares:
    - Pure Python loops
    - NumPy vectorized
    - Numba JIT compiled
    """
    from .numba_kernels import (
        check_symmetry_population,
        check_balance_population,
        check_contiguity_population,
        check_disorientation_population,
        compute_all_constraints_population,
        warm_up_jit
    )
    
    # Warm up JIT
    warm_up_jit()
    
    # Create test data
    population = np.random.randint(0, 4, size=(pop_size, n_plies), dtype=np.int8)
    
    suite = BenchmarkSuite()
    
    # === PURE PYTHON BASELINE ===
    def python_symmetry(pop):
        results = []
        for ind in pop:
            n = len(ind)
            is_sym = all(ind[i] == ind[n-1-i] for i in range(n//2))
            results.append(is_sym)
        return results
    
    suite.add(benchmark_function(
        python_symmetry, (population,),
        iterations=10, name="Python Symmetry"
    ))
    
    # === NUMBA ===
    suite.add(benchmark_function(
        check_symmetry_population, (population,),
        iterations=100, name="Numba Symmetry"
    ))
    
    suite.add(benchmark_function(
        check_balance_population, (population,),
        iterations=100, name="Numba Balance"
    ))
    
    suite.add(benchmark_function(
        check_contiguity_population, (population, 4),
        iterations=100, name="Numba Contiguity"
    ))
    
    suite.add(benchmark_function(
        check_disorientation_population, (population, 45),
        iterations=100, name="Numba Disorientation"
    ))
    
    suite.add(benchmark_function(
        compute_all_constraints_population, (population,),
        iterations=100, name="Numba ALL Constraints"
    ))
    
    return suite


def run_fitness_benchmarks(pop_size: int = 1000, n_plies: int = 32) -> BenchmarkSuite:
    """
    Benchmark fitness evaluation implementations.
    """
    from .fitness_fast import FastFitnessCalculator
    
    calculator = FastFitnessCalculator()
    calculator.warm_up()
    
    population = np.random.randint(0, 4, size=(pop_size, n_plies), dtype=np.int8)
    
    suite = BenchmarkSuite()
    
    # Without cache
    calculator.clear_cache()
    suite.add(benchmark_function(
        calculator.evaluate_population, (population, False),
        iterations=50, name="Fitness (no cache)"
    ))
    
    # With cache (cold)
    calculator.clear_cache()
    suite.add(benchmark_function(
        calculator.evaluate_population, (population, True),
        iterations=1, name="Fitness (cache cold)"
    ))
    
    # With cache (warm)
    suite.add(benchmark_function(
        calculator.evaluate_population, (population, True),
        iterations=50, name="Fitness (cache warm)"
    ))
    
    return suite


def run_full_benchmark(
    pop_sizes: List[int] = [100, 500, 1000, 5000],
    ply_counts: List[int] = [16, 32, 64]
) -> Dict[str, Any]:
    """
    Run comprehensive benchmarks across different configurations.
    
    Returns detailed results for each configuration.
    """
    from .fitness_fast import FastFitnessCalculator
    from .numba_kernels import compute_all_constraints_population, warm_up_jit
    
    warm_up_jit()
    
    results = {
        "configurations": [],
        "constraint_times": [],
        "fitness_times": [],
        "throughput": []
    }
    
    for pop_size in pop_sizes:
        for n_plies in ply_counts:
            config = f"Pop={pop_size}, Plies={n_plies}"
            
            population = np.random.randint(0, 4, size=(pop_size, n_plies), dtype=np.int8)
            
            # Benchmark constraints
            start = time.perf_counter()
            for _ in range(10):
                compute_all_constraints_population(population)
            constraint_time = (time.perf_counter() - start) / 10
            
            # Benchmark fitness
            calculator = FastFitnessCalculator()
            calculator.warm_up()
            
            start = time.perf_counter()
            for _ in range(10):
                calculator.evaluate_population(population, use_cache=False)
            fitness_time = (time.perf_counter() - start) / 10
            
            # Calculate throughput
            throughput = pop_size / fitness_time
            
            results["configurations"].append(config)
            results["constraint_times"].append(constraint_time)
            results["fitness_times"].append(fitness_time)
            results["throughput"].append(throughput)
            
            print(f"{config}: Constraints={constraint_time*1000:.2f}ms, "
                  f"Fitness={fitness_time*1000:.2f}ms, "
                  f"Throughput={throughput:.0f} evals/sec")
    
    return results


def print_benchmark_report() -> None:
    """Print comprehensive benchmark report."""
    print("\n" + "=" * 70)
    print("COMPOSITE SST OPTIMIZER - PERFORMANCE BENCHMARK")
    print("=" * 70)
    
    print("\n--- Constraint Checking Benchmarks ---")
    constraint_suite = run_constraint_benchmarks()
    print(constraint_suite.summary())
    
    speedups = constraint_suite.speedup("Python Symmetry")
    if speedups:
        print("\nSpeedups vs Python baseline:")
        for name, speedup in speedups.items():
            print(f"  {name}: {speedup:.1f}x")
    
    print("\n--- Fitness Evaluation Benchmarks ---")
    fitness_suite = run_fitness_benchmarks()
    print(fitness_suite.summary())
    
    print("\n--- Full Configuration Matrix ---")
    run_full_benchmark(
        pop_sizes=[100, 500, 1000],
        ply_counts=[16, 32]
    )
    
    print("\n" + "=" * 70)
