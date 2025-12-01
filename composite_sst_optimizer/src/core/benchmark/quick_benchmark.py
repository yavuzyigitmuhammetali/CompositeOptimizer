"""
Quick benchmark tests for rapid verification.
"""
from typing import Dict
import time
import numpy as np

from ..genetic.optimizer_fast import FastGeneticOptimizer
from ..genetic.config import GeneticConfig
from ..performance.numba_kernels import warm_up_jit


def quick_single_panel_test(
    ply_count: int = 32,
    generations: int = 50,
    verbose: bool = True
) -> Dict:
    """
    Quick test on single panel.
    
    Use to verify optimizer is working before full benchmark.
    """
    if verbose:
        print("Quick Single Panel Test")
        print("=" * 40)
    
    warm_up_jit()
    
    config = GeneticConfig(population_size=50)
    optimizer = FastGeneticOptimizer(config=config)
    optimizer.initialize_population([ply_count])
    
    start = time.perf_counter()
    
    for progress in optimizer.optimize():
        if verbose and progress.generation % 10 == 0:
            print(f"  Gen {progress.generation}: Fitness={progress.best_fitness:.2f}")
        
        if progress.generation >= generations:
            optimizer.stop()
            break
    
    elapsed = time.perf_counter() - start
    
    result = {
        "ply_count": ply_count,
        "generations": generations,
        "best_fitness": optimizer.get_best_fitness(),
        "time_seconds": elapsed,
        "evals_per_second": optimizer.stats.evaluations_per_second,
        "cache_hit_rate": optimizer.stats.cache_hit_rate
    }
    
    if verbose:
        print(f"\nResults:")
        print(f"  Best Fitness: {result['best_fitness']:.2f}")
        print(f"  Time: {result['time_seconds']:.2f}s")
        print(f"  Throughput: {result['evals_per_second']:,.0f} evals/sec")
        print(f"  Cache Hit Rate: {result['cache_hit_rate']:.1%}")
    
    return result


def quick_multi_panel_test(
    panel_plies: list = [24, 20, 16, 12],
    generations: int = 50,
    verbose: bool = True
) -> Dict:
    """
    Quick test on multiple panels (simplified horseshoe).
    """
    if verbose:
        print(f"\nQuick Multi-Panel Test ({len(panel_plies)} panels)")
        print("=" * 40)
    
    warm_up_jit()
    
    config = GeneticConfig(population_size=50)
    optimizer = FastGeneticOptimizer(config=config)
    optimizer.initialize_population(panel_plies)
    
    start = time.perf_counter()
    
    for progress in optimizer.optimize():
        if verbose and progress.generation % 10 == 0:
            print(f"  Gen {progress.generation}: Fitness={progress.best_fitness:.2f}, "
                  f"Feasible={progress.feasible_ratio:.1%}")
        
        if progress.generation >= generations:
            optimizer.stop()
            break
    
    elapsed = time.perf_counter() - start
    
    return {
        "n_panels": len(panel_plies),
        "total_plies": sum(panel_plies),
        "generations": generations,
        "best_fitness": optimizer.get_best_fitness(),
        "time_seconds": elapsed,
        "throughput": optimizer.stats.evaluations_per_second
    }


def run_all_quick_tests(verbose: bool = True) -> bool:
    """
    Run all quick verification tests.
    
    Returns True if all pass.
    """
    print("\n" + "=" * 60)
    print("QUICK VERIFICATION TESTS")
    print("=" * 60)
    
    all_passed = True
    
    # Test 1: Single panel
    result1 = quick_single_panel_test(verbose=verbose)
    if result1["best_fitness"] <= 0:
        print("❌ Single panel test FAILED")
        all_passed = False
    else:
        print("✓ Single panel test PASSED")
    
    # Test 2: Multi-panel
    result2 = quick_multi_panel_test(verbose=verbose)
    if result2["best_fitness"] <= 0:
        print("❌ Multi-panel test FAILED")
        all_passed = False
    else:
        print("✓ Multi-panel test PASSED")
    
    # Test 3: Performance check
    if result1["evals_per_second"] < 1000:
        print("⚠ Performance warning: throughput below 1000 evals/sec")
    else:
        print(f"✓ Performance OK: {result1['evals_per_second']:,.0f} evals/sec")
    
    print("\n" + "=" * 60)
    if all_passed:
        print("ALL QUICK TESTS PASSED - Ready for full benchmark")
    else:
        print("SOME TESTS FAILED - Check implementation")
    print("=" * 60)
    
    return all_passed
