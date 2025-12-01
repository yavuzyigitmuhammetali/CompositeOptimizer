"""
Scalability and stress testing.

Tests performance and correctness at scale.
"""
from typing import Dict, List, Callable, Any, Optional
from dataclasses import dataclass
import numpy as np
import time
import tracemalloc
import traceback


@dataclass
class ScalabilityResult:
    """Result of scalability test."""
    configuration: str
    ply_count: int
    panel_count: int
    population_size: int
    
    execution_time: float
    evaluations_per_second: float
    memory_peak_mb: float
    
    correctness_passed: bool
    errors: List[str]


class ScalabilityTester:
    """
    Tests optimizer scalability to large problems.
    """
    
    @staticmethod
    def test_scaling(
        optimizer_factory: Callable,
        configurations: List[Dict],
        generations: int = 20
    ) -> List[ScalabilityResult]:
        """
        Test scaling across configurations.
        
        Args:
            optimizer_factory: Creates optimizer from config
            configurations: List of config dicts with ply_count, panel_count, pop_size
            generations: Generations to run each test
            
        Returns:
            List of ScalabilityResult
        """
        results = []
        
        for config in configurations:
            result = ScalabilityTester._run_single_test(
                optimizer_factory, config, generations
            )
            results.append(result)
            
            print(f"Config {config}: {result.execution_time:.2f}s, "
                  f"{result.evaluations_per_second:.0f} evals/sec, "
                  f"{result.memory_peak_mb:.1f} MB")
        
        return results
    
    @staticmethod
    def _run_single_test(
        optimizer_factory: Callable,
        config: Dict,
        generations: int
    ) -> ScalabilityResult:
        """Run single scalability test."""
        errors = []
        
        # Start memory tracking
        tracemalloc.start()
        
        start_time = time.perf_counter()
        total_evaluations = 0
        
        try:
            optimizer = optimizer_factory(config)
            
            for progress in optimizer.optimize():
                total_evaluations = progress.generation * config.get("pop_size", 100)
                
                if progress.generation >= generations:
                    optimizer.stop()
                    break
            
        except Exception as e:
            errors.append(f"Execution error: {str(e)}")
            traceback.print_exc()
        
        execution_time = time.perf_counter() - start_time
        
        # Get memory stats
        current, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        
        # Calculate metrics
        evals_per_sec = total_evaluations / execution_time if execution_time > 0 else 0
        
        return ScalabilityResult(
            configuration=str(config),
            ply_count=config.get("ply_count", 0),
            panel_count=config.get("panel_count", 1),
            population_size=config.get("pop_size", 100),
            execution_time=execution_time,
            evaluations_per_second=evals_per_sec,
            memory_peak_mb=peak / (1024 * 1024),
            correctness_passed=len(errors) == 0,
            errors=errors
        )
    
    @staticmethod
    def get_standard_configurations() -> List[Dict]:
        """Get standard scaling test configurations."""
        return [
            # Small (fast verification)
            {"ply_count": 16, "panel_count": 1, "pop_size": 50},
            {"ply_count": 16, "panel_count": 3, "pop_size": 50},
            
            # Medium (typical use)
            {"ply_count": 32, "panel_count": 5, "pop_size": 100},
            {"ply_count": 48, "panel_count": 10, "pop_size": 100},
            
            # Large (stress test)
            {"ply_count": 64, "panel_count": 18, "pop_size": 200},
            {"ply_count": 100, "panel_count": 25, "pop_size": 200},
            
            # Extreme (limit test)
            {"ply_count": 100, "panel_count": 50, "pop_size": 500},
        ]


class MemoryLeakDetector:
    """
    Detects memory leaks in long-running optimization.
    """
    
    @staticmethod
    def test_memory_stability(
        optimizer_factory: Callable,
        config: Dict,
        iterations: int = 100,
        max_growth_mb: float = 100
    ) -> Dict:
        """
        Test for memory leaks over many iterations.
        
        Args:
            optimizer_factory: Creates optimizer
            config: Configuration
            iterations: Number of optimization restarts
            max_growth_mb: Maximum acceptable memory growth
            
        Returns:
            Test results dict
        """
        import gc
        
        tracemalloc.start()
        
        memory_snapshots = []
        
        for i in range(iterations):
            # Create and run optimizer
            optimizer = optimizer_factory(config)
            
            for progress in optimizer.optimize():
                if progress.generation >= 10:
                    optimizer.stop()
                    break
            
            # Force garbage collection
            del optimizer
            gc.collect()
            
            # Record memory
            current, peak = tracemalloc.get_traced_memory()
            memory_snapshots.append(current / (1024 * 1024))
            
            if i % 10 == 0:
                print(f"Iteration {i}: {memory_snapshots[-1]:.1f} MB")
        
        tracemalloc.stop()
        
        # Analyze growth
        initial = memory_snapshots[0]
        final = memory_snapshots[-1]
        growth = final - initial
        
        return {
            "iterations": iterations,
            "initial_mb": initial,
            "final_mb": final,
            "growth_mb": growth,
            "passed": growth < max_growth_mb,
            "memory_timeline": memory_snapshots
        }


class StabilityTester:
    """
    Tests long-running stability.
    """
    
    @staticmethod
    def test_long_run_stability(
        optimizer_factory: Callable,
        config: Dict,
        generations: int = 1000,
        check_interval: int = 100
    ) -> Dict:
        """
        Test stability over long optimization run.
        
        Args:
            optimizer_factory: Creates optimizer
            config: Configuration
            generations: Total generations to run
            check_interval: How often to check fitness
            
        Returns:
            Stability results
        """
        results = {
            "generations": generations,
            "fitness_history": [],
            "anomalies": [],
            "passed": True
        }
        
        optimizer = optimizer_factory(config)
        
        prev_best = float('-inf')
        
        for progress in optimizer.optimize():
            if progress.generation % check_interval == 0:
                results["fitness_history"].append({
                    "generation": progress.generation,
                    "fitness": progress.best_fitness
                })
                
                # Check for anomalies
                if progress.best_fitness < prev_best - 100:
                    results["anomalies"].append({
                        "generation": progress.generation,
                        "type": "fitness_drop",
                        "details": f"Fitness dropped from {prev_best} to {progress.best_fitness}"
                    })
                
                prev_best = max(prev_best, progress.best_fitness)
            
            if progress.generation >= generations:
                optimizer.stop()
                break
        
        results["passed"] = len(results["anomalies"]) == 0
        
        return results
