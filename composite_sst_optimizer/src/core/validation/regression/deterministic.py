"""
Deterministic reproducibility testing.

Ensures GA produces identical results with same seed.
"""
from typing import Callable, Any, Dict, List, Tuple, Optional
from dataclasses import dataclass
import numpy as np
import time


@dataclass
class ReproducibilityResult:
    """Result of reproducibility test."""
    test_name: str
    is_reproducible: bool
    run1_result: Any
    run2_result: Any
    difference: Optional[str] = None


class DeterministicTester:
    """
    Tests deterministic reproducibility of GA operations.
    
    Critical for:
    1. Debugging - same inputs must give same outputs
    2. Validation - can reproduce published results
    3. Testing - regression tests are meaningful
    """
    
    @staticmethod
    def test_reproducibility(
        func: Callable,
        args: tuple = (),
        kwargs: dict = None,
        seed: int = 42,
        n_runs: int = 2
    ) -> ReproducibilityResult:
        """
        Test if function produces identical results with same seed.
        
        Args:
            func: Function to test
            args: Positional arguments
            kwargs: Keyword arguments
            seed: Random seed to use
            n_runs: Number of runs to compare
            
        Returns:
            ReproducibilityResult
        """
        kwargs = kwargs or {}
        results = []
        
        for _ in range(n_runs):
            np.random.seed(seed)
            result = func(*args, **kwargs)
            
            # Convert to comparable form
            if isinstance(result, np.ndarray):
                result = result.tolist()
            
            results.append(result)
        
        # Compare all runs
        is_reproducible = all(r == results[0] for r in results)
        
        difference = None
        if not is_reproducible:
            difference = f"Run results differ: {results}"
        
        return ReproducibilityResult(
            test_name=func.__name__,
            is_reproducible=is_reproducible,
            run1_result=results[0],
            run2_result=results[1] if len(results) > 1 else None,
            difference=difference
        )
    
    @staticmethod
    def test_ga_reproducibility(
        optimizer_factory: Callable,
        config: Dict,
        seed: int = 42,
        generations: int = 10
    ) -> ReproducibilityResult:
        """
        Test GA optimizer reproducibility.
        
        Args:
            optimizer_factory: Function that creates optimizer
            config: Configuration dict
            seed: Random seed
            generations: Generations to run
            
        Returns:
            ReproducibilityResult
        """
        results = []
        
        for run in range(2):
            np.random.seed(seed)
            
            optimizer = optimizer_factory(config)
            
            # Run for specified generations
            final_fitness = None
            for progress in optimizer.optimize():
                if progress.generation >= generations:
                    final_fitness = progress.best_fitness
                    optimizer.stop()
                    break
            
            results.append({
                "fitness": final_fitness,
                "best_sequence": optimizer.get_best_solution()
            })
        
        # Compare
        is_reproducible = (
            results[0]["fitness"] == results[1]["fitness"]
        )
        
        return ReproducibilityResult(
            test_name="GA Optimization",
            is_reproducible=is_reproducible,
            run1_result=results[0]["fitness"],
            run2_result=results[1]["fitness"],
            difference=None if is_reproducible else f"Fitness diff: {results[0]['fitness']} vs {results[1]['fitness']}"
        )


class RegressionTestSuite:
    """
    Suite of regression tests with known-good results.
    """
    
    def __init__(self):
        self.golden_results: Dict[str, Any] = {}
    
    def register_golden(self, test_name: str, expected_result: Any) -> None:
        """Register a known-good result."""
        self.golden_results[test_name] = expected_result
    
    def run_regression(
        self,
        test_name: str,
        func: Callable,
        args: tuple = (),
        kwargs: dict = None,
        tolerance: float = 1e-6
    ) -> Tuple[bool, str]:
        """
        Run regression test against golden result.
        
        Returns:
            (passed, message)
        """
        if test_name not in self.golden_results:
            return False, f"No golden result registered for {test_name}"
        
        kwargs = kwargs or {}
        actual = func(*args, **kwargs)
        expected = self.golden_results[test_name]
        
        # Compare based on type
        if isinstance(expected, float):
            passed = abs(actual - expected) < tolerance
            msg = f"Expected {expected}, got {actual}, diff={abs(actual-expected)}"
        elif isinstance(expected, (list, np.ndarray)):
            passed = np.allclose(actual, expected, atol=tolerance)
            msg = f"Array comparison: {'PASS' if passed else 'FAIL'}"
        else:
            passed = actual == expected
            msg = f"Expected {expected}, got {actual}"
        
        return passed, msg


class StatisticalValidator:
    """
    Statistical validation over multiple runs.
    
    For stochastic algorithms, we need statistical measures
    rather than exact reproduction.
    """
    
    @staticmethod
    def validate_convergence(
        optimizer_factory: Callable,
        config: Dict,
        target_fitness: float,
        n_runs: int = 30,
        max_generations: int = 500,
        success_threshold: float = 0.80
    ) -> Dict:
        """
        Validate GA convergence over multiple runs.
        
        Args:
            optimizer_factory: Function to create optimizer
            config: Configuration
            target_fitness: Target fitness to achieve
            n_runs: Number of independent runs
            max_generations: Max generations per run
            success_threshold: Required success rate (0.8 = 80%)
            
        Returns:
            Validation results dict
        """
        results = {
            "n_runs": n_runs,
            "successes": 0,
            "failures": 0,
            "fitness_values": [],
            "generations_to_converge": [],
            "success_rate": 0.0,
            "mean_fitness": 0.0,
            "std_fitness": 0.0,
        }
        
        for run in range(n_runs):
            seed = 1000 + run  # Different seed each run
            np.random.seed(seed)
            
            optimizer = optimizer_factory(config)
            
            converged = False
            converge_gen = max_generations
            final_fitness = 0
            
            for progress in optimizer.optimize():
                if progress.best_fitness >= target_fitness:
                    converged = True
                    converge_gen = progress.generation
                    final_fitness = progress.best_fitness
                    optimizer.stop()
                    break
                
                if progress.generation >= max_generations:
                    final_fitness = progress.best_fitness
                    optimizer.stop()
                    break
            
            if converged:
                results["successes"] += 1
            else:
                results["failures"] += 1
            
            results["fitness_values"].append(final_fitness)
            if converged:
                results["generations_to_converge"].append(converge_gen)
        
        # Calculate statistics
        results["success_rate"] = results["successes"] / n_runs
        results["mean_fitness"] = np.mean(results["fitness_values"])
        results["std_fitness"] = np.std(results["fitness_values"])
        
        if results["generations_to_converge"]:
            results["mean_generations"] = np.mean(results["generations_to_converge"])
        
        # Determine if validation passed
        results["passed"] = results["success_rate"] >= success_threshold
        
        return results
