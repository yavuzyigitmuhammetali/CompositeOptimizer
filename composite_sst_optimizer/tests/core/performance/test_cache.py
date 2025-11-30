"""Tests for high-performance caching."""
import pytest
import numpy as np
from src.core.performance.cache import FastSolutionCache


class TestFastSolutionCache:
    def test_put_and_get(self):
        cache = FastSolutionCache(max_size=100)
        
        chrom = np.array([0, 1, 2, 3, 3, 2, 1, 0], dtype=np.int8)
        
        cache.put(chrom, fitness=100.0, is_feasible=True)
        
        entry = cache.get(chrom)
        
        assert entry is not None
        assert entry.fitness == 100.0
        assert entry.is_feasible == True
    
    def test_cache_miss(self):
        cache = FastSolutionCache(max_size=100)
        
        chrom = np.array([0, 1, 2, 3], dtype=np.int8)
        
        entry = cache.get(chrom)
        
        assert entry is None
        assert cache.misses == 1
    
    def test_hit_rate_tracking(self):
        cache = FastSolutionCache(max_size=100)
        
        chrom = np.array([0, 1, 2, 3], dtype=np.int8)
        cache.put(chrom, fitness=50.0)
        
        # 3 hits
        cache.get(chrom)
        cache.get(chrom)
        cache.get(chrom)
        
        # 1 miss
        cache.get(np.array([1, 2, 3, 0], dtype=np.int8))
        
        assert cache.hits == 3
        assert cache.misses == 1  # 1 new miss
        assert cache.hit_rate > 0.5
    
    def test_lru_eviction(self):
        cache = FastSolutionCache(max_size=3)
        
        # Add 3 items
        cache.put(np.array([0, 0, 0, 0], dtype=np.int8), fitness=1.0)
        cache.put(np.array([1, 1, 1, 1], dtype=np.int8), fitness=2.0)
        cache.put(np.array([2, 2, 2, 2], dtype=np.int8), fitness=3.0)
        
        assert cache.size == 3
        
        # Add 4th item - should evict first
        cache.put(np.array([3, 3, 3, 3], dtype=np.int8), fitness=4.0)
        
        assert cache.size == 3
        assert cache.evictions == 1
        
        # First item should be evicted
        assert cache.get(np.array([0, 0, 0, 0], dtype=np.int8)) is None
    
    def test_batch_lookup(self):
        cache = FastSolutionCache(max_size=100)
        
        # Pre-populate some entries
        cache.put(np.array([0, 1, 2, 3], dtype=np.int8), fitness=10.0)
        cache.put(np.array([3, 2, 1, 0], dtype=np.int8), fitness=20.0)
        
        # Create population with mix of cached and new
        population = np.array([
            [0, 1, 2, 3],  # Cached
            [1, 1, 1, 1],  # Not cached
            [3, 2, 1, 0],  # Cached
            [2, 2, 2, 2],  # Not cached
        ], dtype=np.int8)
        
        fitness, is_cached, miss_indices = cache.batch_lookup(population)
        
        assert is_cached[0] == True
        assert is_cached[1] == False
        assert is_cached[2] == True
        assert is_cached[3] == False
        
        assert fitness[0] == 10.0
        assert np.isnan(fitness[1])
        assert fitness[2] == 20.0
        
        assert list(miss_indices) == [1, 3]
    
    def test_thread_safety(self):
        """Test cache under concurrent access."""
        import threading
        
        cache = FastSolutionCache(max_size=1000)
        errors = []
        
        def worker(thread_id):
            try:
                for i in range(100):
                    chrom = np.array([thread_id, i, 0, 0], dtype=np.int8)
                    cache.put(chrom, fitness=float(thread_id * 100 + i))
                    cache.get(chrom)
            except Exception as e:
                errors.append(e)
        
        threads = [threading.Thread(target=worker, args=(i,)) for i in range(10)]
        
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        
        assert len(errors) == 0, f"Thread errors: {errors}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
