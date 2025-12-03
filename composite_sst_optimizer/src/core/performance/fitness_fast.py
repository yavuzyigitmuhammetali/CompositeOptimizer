"""
High-performance fitness calculator.

Combines Numba JIT kernels, vectorized operations, and caching
for maximum throughput.
"""
from typing import Optional, Tuple
import numpy as np

from .numba_kernels import (
    compute_all_constraints_population,
    compute_penalties_population,
    encode_angles,
    warm_up_jit
)
from .cache import FastSolutionCache
from ..genetic.fitness import calculate_fitness_feasibility_first, INFEASIBLE_PENALTY


class FastFitnessCalculator:
    """
    High-performance fitness calculator for GA optimization.
    
    Achieves 10-100x speedup through:
    1. Numba JIT compiled constraint checking
    2. Vectorized population-wide operations
    3. Smart caching with xxhash
    4. Batch processing for cache efficiency
    
    Usage:
        calculator = FastFitnessCalculator()
        calculator.warm_up()  # Trigger JIT compilation
        
        fitness = calculator.evaluate_population(population)
    """
    
    def __init__(
        self,
        base_score: float = 1000.0,
        hard_penalty: float = 1000.0,
        soft_penalty: float = 100.0,
        cache_size: int = 100_000,
        max_contiguous: int = 4,
        max_disorientation: int = 45,
        min_percent: float = 0.1
    ):
        """
        Args:
            base_score: Starting fitness for feasible solutions
            hard_penalty: Penalty for hard constraint violations
            soft_penalty: Penalty for soft constraint violations
            cache_size: Maximum cache entries
            max_contiguous: Contiguity limit
            max_disorientation: Max angle change
            min_percent: 10% rule threshold
        """
        self.base_score = base_score
        self.hard_penalty = hard_penalty
        self.soft_penalty = soft_penalty
        
        self.max_contiguous = max_contiguous
        self.max_disorientation = max_disorientation
        self.min_percent = min_percent
        
        # Initialize cache
        self.cache = FastSolutionCache(max_size=cache_size)
        
        # JIT warm-up flag
        self._warmed_up = False
    
    def warm_up(self) -> None:
        """
        Trigger JIT compilation for all kernels.
        
        Call this ONCE at startup to avoid latency during optimization.
        """
        if not self._warmed_up:
            warm_up_jit()
            self._warmed_up = True
    
    def evaluate_population(
        self,
        population: np.ndarray,
        use_cache: bool = True,
        generation: int = 0
    ) -> np.ndarray:
        """
        Evaluate fitness for entire population.
        
        This is the MAIN ENTRY POINT for fitness evaluation.
        
        Args:
            population: 2D array (pop_size, n_plies) of ENCODED angles (0-3)
            use_cache: Whether to use caching
            generation: Current generation (for cache stats)
            
        Returns:
            1D array (pop_size,) of fitness values
        """
        n_pop = population.shape[0]
        
        if use_cache:
            # Batch cache lookup
            fitness, is_cached, miss_indices = self.cache.batch_lookup(population)
            
            if len(miss_indices) > 0:
                # Compute only for cache misses
                miss_pop = population[miss_indices]
                miss_fitness = self._compute_fitness_batch(miss_pop)
                
                # Update cache and results
                for i, idx in enumerate(miss_indices):
                    fitness[idx] = miss_fitness[i]
                    self.cache.put(
                        population[idx],
                        miss_fitness[i],
                        is_feasible=(miss_fitness[i] > 0),
                        generation=generation
                    )
            
            return fitness
        else:
            return self._compute_fitness_batch(population)
    
    def _compute_fitness_batch(self, population: np.ndarray) -> np.ndarray:
        """
        Compute fitness for batch without caching.
        
        Uses Numba JIT kernels for maximum performance.
        """
        # Compute all constraints in one parallel pass
        (is_feasible, sym_ok, bal_ok, cont_ok, 
         dis_ok, ten_ok, cov_ok) = compute_all_constraints_population(
            population,
            max_contiguous=self.max_contiguous,
            max_disorientation=self.max_disorientation,
            min_percent=self.min_percent,
            check_covering=True
        )
        
        # Compute penalty scores
        penalties = compute_penalties_population(
            population,
            max_contiguous=self.max_contiguous,
            max_disorientation=self.max_disorientation,
            min_percent=self.min_percent,
            w_symmetry=self.hard_penalty,
            w_balance=self.hard_penalty,
            w_contiguity=self.soft_penalty,
            w_disorientation=self.soft_penalty,
            w_ten_percent=self.soft_penalty / 5
        )
        
        # Calculate feasibility-first fitness (convert cost to score)
        fitness = np.empty(len(population), dtype=np.float64)
        for i in range(len(population)):
            violations = {
                "symmetry": 0.0 if sym_ok[i] else 1.0,
                "balance": 0.0 if bal_ok[i] else 1.0,
                "contiguity": 0.0 if cont_ok[i] else 1.0,
                "disorientation": 0.0 if dis_ok[i] else 1.0,
                "ten_percent": 0.0 if ten_ok[i] else 1.0,
                "covering": 0.0 if cov_ok[i] else 1.0,
            }
            cost = calculate_fitness_feasibility_first(
                mass=float(penalties[i]),
                is_feasible=bool(is_feasible[i]),
                constraint_violations=violations,
                buckling_factor=1.0
            )
            # High score for feasible solutions, infeasible heavily penalized
            fitness[i] = INFEASIBLE_PENALTY - cost
        
        return fitness
    
    def evaluate_single(self, chromosome: np.ndarray) -> Tuple[float, bool, dict]:
        """
        Evaluate single chromosome with detailed results.
        
        Args:
            chromosome: 1D array of encoded angles
            
        Returns:
            (fitness, is_feasible, constraint_details)
        """
        # Reshape for batch function
        pop = chromosome.reshape(1, -1)
        
        (is_feasible, sym_ok, bal_ok, cont_ok, 
         dis_ok, ten_ok, cov_ok) = compute_all_constraints_population(
            pop,
            max_contiguous=self.max_contiguous,
            max_disorientation=self.max_disorientation,
            min_percent=self.min_percent
        )
        
        penalties = compute_penalties_population(
            pop,
            max_contiguous=self.max_contiguous,
            max_disorientation=self.max_disorientation,
            min_percent=self.min_percent,
            w_symmetry=self.hard_penalty,
            w_balance=self.hard_penalty,
            w_contiguity=self.soft_penalty,
            w_disorientation=self.soft_penalty,
            w_ten_percent=self.soft_penalty / 5
        )
        violations = {
            "symmetry": 0.0 if sym_ok[0] else 1.0,
            "balance": 0.0 if bal_ok[0] else 1.0,
            "contiguity": 0.0 if cont_ok[0] else 1.0,
            "disorientation": 0.0 if dis_ok[0] else 1.0,
            "ten_percent": 0.0 if ten_ok[0] else 1.0,
            "covering": 0.0 if cov_ok[0] else 1.0,
        }
        cost = calculate_fitness_feasibility_first(
            mass=float(penalties[0]),
            is_feasible=bool(is_feasible[0]),
            constraint_violations=violations,
            buckling_factor=1.0
        )
        fitness = INFEASIBLE_PENALTY - cost
        
        details = {
            "symmetry": bool(sym_ok[0]),
            "balance": bool(bal_ok[0]),
            "contiguity": bool(cont_ok[0]),
            "disorientation": bool(dis_ok[0]),
            "ten_percent": bool(ten_ok[0]),
            "covering": bool(cov_ok[0]),
            "penalty": penalties[0]
        }
        
        return fitness, bool(is_feasible[0]), details
    
    def get_cache_stats(self) -> dict:
        """Get cache statistics."""
        return self.cache.get_stats()
    
    def clear_cache(self) -> None:
        """Clear fitness cache."""
        self.cache.clear()
