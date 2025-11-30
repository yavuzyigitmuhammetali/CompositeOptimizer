"""
High-performance computation package.

Provides optimized implementations of constraint checking,
fitness evaluation, and genetic operators.
"""
from .numba_kernels import (
    check_symmetry_single,
    check_symmetry_population,
    check_balance_single,
    check_balance_population,
    check_contiguity_single,
    check_contiguity_population,
    check_disorientation_single,
    check_disorientation_population,
    check_ten_percent_rule,
    check_ten_percent_population,
    check_covering_rule,
    compute_all_constraints_population,
    compute_penalties_population,
    encode_angles,
    decode_angles,
    warm_up_jit,
    ANGLE_VALUES,
    ANGLE_DIFF_MATRIX
)

from .vectorized_ops import (
    vectorized_tournament_selection,
    vectorized_uniform_crossover,
    vectorized_mutation,
    vectorized_balanced_mutation,
    vectorized_swap_mutation,
    create_random_population
)

from .cache import FastSolutionCache, CacheEntry

from .fitness_fast import FastFitnessCalculator

from .benchmark import (
    BenchmarkResult,
    BenchmarkSuite,
    benchmark_function,
    run_constraint_benchmarks,
    run_fitness_benchmarks,
    run_full_benchmark,
    print_benchmark_report
)

__all__ = [
    # Numba kernels
    "check_symmetry_single",
    "check_symmetry_population",
    "check_balance_single",
    "check_balance_population",
    "check_contiguity_single",
    "check_contiguity_population",
    "check_disorientation_single",
    "check_disorientation_population",
    "check_ten_percent_rule",
    "check_ten_percent_population",
    "check_covering_rule",
    "compute_all_constraints_population",
    "compute_penalties_population",
    "encode_angles",
    "decode_angles",
    "warm_up_jit",
    "ANGLE_VALUES",
    "ANGLE_DIFF_MATRIX",
    
    # Vectorized operations
    "vectorized_tournament_selection",
    "vectorized_uniform_crossover",
    "vectorized_mutation",
    "vectorized_balanced_mutation",
    "vectorized_swap_mutation",
    "create_random_population",
    
    # Cache
    "FastSolutionCache",
    "CacheEntry",
    
    # Fast fitness
    "FastFitnessCalculator",
    
    # Benchmarking
    "BenchmarkResult",
    "BenchmarkSuite",
    "benchmark_function",
    "run_constraint_benchmarks",
    "run_fitness_benchmarks",
    "run_full_benchmark",
    "print_benchmark_report",
]
