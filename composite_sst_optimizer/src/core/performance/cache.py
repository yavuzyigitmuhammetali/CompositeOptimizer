"""
High-performance solution caching with xxhash.

xxhash provides ~10μs hashing for 100-element arrays,
compared to ~100μs for standard Python hash(tobytes()).
"""
from collections import OrderedDict
from typing import Optional, Dict, Any, Tuple
from dataclasses import dataclass
import numpy as np
import threading

try:
    import xxhash
    HAS_XXHASH = True
except ImportError:
    HAS_XXHASH = False
    print("Warning: xxhash not installed. Using slower fallback hash.")


@dataclass
class CacheEntry:
    """Entry in the solution cache."""
    fitness: float
    is_feasible: bool
    constraint_violations: int
    hit_count: int = 1
    generation_added: int = 0


class FastSolutionCache:
    """
    High-performance LRU cache for chromosome fitness.
    
    Uses xxhash for fast array hashing (~10μs per hash).
    Thread-safe for parallel fitness evaluation.
    
    Performance:
    - Typical GA: 20-50% cache hit rate
    - Cache lookup: ~15μs (vs ~1ms fitness evaluation)
    - Memory: ~100 bytes per entry
    """
    
    def __init__(
        self,
        max_size: int = 100_000,
        max_memory_mb: int = 100
    ):
        """
        Args:
            max_size: Maximum number of cached entries
            max_memory_mb: Maximum memory usage in MB
        """
        self.max_size = max_size
        self.max_memory_bytes = max_memory_mb * 1024 * 1024
        
        self._cache: OrderedDict[int, CacheEntry] = OrderedDict()
        self._lock = threading.Lock()
        
        # Statistics
        self.hits = 0
        self.misses = 0
        self.evictions = 0
        self._current_memory = 0
    
    def _compute_hash(self, chromosome: np.ndarray) -> int:
        """
        Compute fast hash of chromosome.
        
        Uses xxhash if available, falls back to Python hash.
        """
        if HAS_XXHASH:
            # xxhash can hash buffer directly - very fast
            return xxhash.xxh64(chromosome).intdigest()
        else:
            # Fallback: slower but works
            return hash(chromosome.tobytes())
    
    def get(self, chromosome: np.ndarray) -> Optional[CacheEntry]:
        """
        Get cached entry for chromosome.
        
        Args:
            chromosome: NumPy array (encoded angles)
            
        Returns:
            CacheEntry if found, None otherwise
        """
        key = self._compute_hash(chromosome)
        
        with self._lock:
            if key in self._cache:
                self.hits += 1
                entry = self._cache[key]
                entry.hit_count += 1
                
                # Move to end (most recently used)
                self._cache.move_to_end(key)
                
                return entry
            
            self.misses += 1
            return None
    
    def put(
        self,
        chromosome: np.ndarray,
        fitness: float,
        is_feasible: bool = True,
        violations: int = 0,
        generation: int = 0
    ) -> None:
        """
        Store result in cache.
        
        Args:
            chromosome: NumPy array
            fitness: Fitness value
            is_feasible: Whether solution satisfies all constraints
            violations: Number of constraint violations
            generation: Generation when evaluated
        """
        key = self._compute_hash(chromosome)
        
        with self._lock:
            # Check if already exists
            if key in self._cache:
                self._cache.move_to_end(key)
                return
            
            # Evict if necessary (LRU)
            entry_size = 100  # Approximate bytes per entry
            
            while (len(self._cache) >= self.max_size or 
                   self._current_memory + entry_size > self.max_memory_bytes):
                if not self._cache:
                    break
                self._cache.popitem(last=False)
                self.evictions += 1
                self._current_memory -= entry_size
            
            # Add new entry
            self._cache[key] = CacheEntry(
                fitness=fitness,
                is_feasible=is_feasible,
                constraint_violations=violations,
                generation_added=generation
            )
            self._current_memory += entry_size
    
    def get_or_compute(
        self,
        chromosome: np.ndarray,
        compute_func,
        generation: int = 0
    ) -> Tuple[float, bool]:
        """
        Get from cache or compute and store.
        
        Args:
            chromosome: NumPy array
            compute_func: Function that returns (fitness, is_feasible, violations)
            generation: Current generation
            
        Returns:
            (fitness, is_feasible)
        """
        cached = self.get(chromosome)
        if cached is not None:
            return cached.fitness, cached.is_feasible
        
        # Compute
        fitness, is_feasible, violations = compute_func(chromosome)
        
        # Store
        self.put(chromosome, fitness, is_feasible, violations, generation)
        
        return fitness, is_feasible
    
    def batch_lookup(
        self,
        population: np.ndarray
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Batch lookup for entire population.
        
        Args:
            population: 2D array (pop_size, n_plies)
            
        Returns:
            - fitness: Array with cached values (NaN for misses)
            - is_cached: Boolean mask of cached entries
            - cache_indices: Indices of non-cached entries
        """
        n_pop = population.shape[0]
        fitness = np.full(n_pop, np.nan)
        is_cached = np.zeros(n_pop, dtype=bool)
        
        with self._lock:
            for i in range(n_pop):
                key = self._compute_hash(population[i])
                if key in self._cache:
                    entry = self._cache[key]
                    fitness[i] = entry.fitness
                    is_cached[i] = True
                    entry.hit_count += 1
                    self._cache.move_to_end(key)
                    self.hits += 1
                else:
                    self.misses += 1
        
        cache_miss_indices = np.where(~is_cached)[0]
        
        return fitness, is_cached, cache_miss_indices
    
    def clear(self) -> None:
        """Clear all cached entries."""
        with self._lock:
            self._cache.clear()
            self._current_memory = 0
    
    @property
    def size(self) -> int:
        """Current number of cached entries."""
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
            "hit_rate": f"{self.hit_rate:.2%}",
            "evictions": self.evictions,
            "memory_mb": self._current_memory / (1024 * 1024)
        }
    
    def __len__(self) -> int:
        return self.size
    
    def __repr__(self) -> str:
        return f"FastSolutionCache(size={self.size}, hit_rate={self.hit_rate:.2%})"
