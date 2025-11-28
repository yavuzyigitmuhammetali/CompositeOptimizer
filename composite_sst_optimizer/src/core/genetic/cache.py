"""
Solution caching for genetic algorithm.

Prevents redundant fitness evaluations for identical chromosomes.
"""
from __future__ import annotations

import threading
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any, Dict, Optional


@dataclass
class CacheEntry:
    """Entry in the solution cache."""

    fitness: float
    is_feasible: bool
    violations: int
    hit_count: int = 1
    generation_added: int = 0


class SolutionCache:
    """
    Thread-safe LRU cache for evaluated solutions.
    
    Prevents redundant fitness calculations for identical laminates.
    """

    def __init__(self, max_size: int = 100_000):
        self.max_size = max_size
        self._cache: OrderedDict[int, CacheEntry] = OrderedDict()
        self._lock = threading.Lock()

        self.hits = 0
        self.misses = 0
        self.evictions = 0

    def get(self, key: int) -> Optional[CacheEntry]:
        """
        Get cached result for chromosome hash.
        
        Args:
            key: Chromosome hash
            
        Returns:
            CacheEntry if found, None otherwise
        """
        with self._lock:
            if key in self._cache:
                self.hits += 1
                entry = self._cache[key]
                entry.hit_count += 1
                self._cache.move_to_end(key)
                return entry

            self.misses += 1
            return None

    def put(self, key: int, fitness: float, is_feasible: bool = True, violations: int = 0, generation: int = 0) -> None:
        """
        Store result in cache.
        
        Args:
            key: Chromosome hash
            fitness: Fitness value
            is_feasible: Whether solution is feasible
            violations: Number of violations
            generation: Generation when evaluated
        """
        with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
                return

            while len(self._cache) >= self.max_size:
                self._cache.popitem(last=False)
                self.evictions += 1

            self._cache[key] = CacheEntry(
                fitness=fitness,
                is_feasible=is_feasible,
                violations=violations,
                generation_added=generation,
            )

    def contains(self, key: int) -> bool:
        """Check if key exists in cache."""
        with self._lock:
            return key in self._cache

    def clear(self) -> None:
        """Clear all cached entries."""
        with self._lock:
            self._cache.clear()

    @property
    def size(self) -> int:
        """Current cache size."""
        return len(self._cache)

    @property
    def hit_rate(self) -> float:
        """Cache hit rate (0-1)."""
        total = self.hits + self.misses
        return self.hits / total if total > 0 else 0.0

    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        return {
            "size": self.size,
            "max_size": self.max_size,
            "hits": self.hits,
            "misses": self.misses,
            "hit_rate": self.hit_rate,
            "evictions": self.evictions,
        }

    def __len__(self) -> int:
        return self.size


class CachedFitnessEvaluator:
    """
    Fitness evaluator with caching support.
    
    Wraps a fitness calculator and caches results.
    """

    def __init__(self, fitness_calculator, cache: Optional[SolutionCache] = None):
        from ..rules.fitness import FitnessCalculator

        self.calculator: FitnessCalculator = fitness_calculator
        self.cache = cache or SolutionCache()

    def evaluate(self, chromosome, generation: int = 0) -> float:
        """
        Evaluate chromosome with caching.
        
        Args:
            chromosome: Chromosome to evaluate
            generation: Current generation number
            
        Returns:
            Fitness value
        """
        key = chromosome.get_hash()

        cached = self.cache.get(key)
        if cached is not None:
            return cached.fitness

        laminate = chromosome.to_laminate()
        result = self.calculator.calculate_laminate_fitness(laminate)

        self.cache.put(
            key=key,
            fitness=result.fitness,
            is_feasible=result.is_feasible,
            violations=result.evaluation.violation_count,
            generation=generation,
        )

        return result.fitness

    def evaluate_batch(self, chromosomes: list, generation: int = 0) -> list:
        """
        Evaluate multiple chromosomes.
        
        Args:
            chromosomes: List of chromosomes
            generation: Current generation
            
        Returns:
            List of fitness values
        """
        return [self.evaluate(c, generation) for c in chromosomes]
