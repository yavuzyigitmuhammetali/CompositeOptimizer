"""Tests for benchmarking utilities."""
import pytest
import numpy as np
from src.core.performance.benchmark import (
    benchmark_function,
    BenchmarkResult,
    BenchmarkSuite,
    run_constraint_benchmarks
)


class TestBenchmarking:
    def test_benchmark_function(self):
        def simple_func(x):
            return x * 2
        
        result = benchmark_function(
            simple_func,
            args=(np.array([1, 2, 3]),),
            iterations=10,
            warmup=2,
            name="double"
        )
        
        assert isinstance(result, BenchmarkResult)
        assert result.name == "double"
        assert result.iterations == 10
        assert result.mean_time > 0
        assert result.throughput > 0
    
    def test_benchmark_suite(self):
        suite = BenchmarkSuite()
        
        suite.add(BenchmarkResult(
            name="fast", iterations=100, total_time=0.1,
            mean_time=0.001, std_time=0.0001, min_time=0.0009,
            max_time=0.0011, throughput=1000
        ))
        
        suite.add(BenchmarkResult(
            name="slow", iterations=100, total_time=1.0,
            mean_time=0.01, std_time=0.001, min_time=0.009,
            max_time=0.011, throughput=100
        ))
        
        speedups = suite.speedup("slow")
        
        assert speedups["fast"] == 10.0  # 10x faster
        assert speedups["slow"] == 1.0   # Baseline
    
    def test_constraint_benchmarks_run(self):
        """Ensure benchmark suite runs without errors."""
        suite = run_constraint_benchmarks(pop_size=100, n_plies=16)
        
        assert len(suite.results) > 0
        
        # All results should have positive throughput
        for result in suite.results:
            assert result.throughput > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
